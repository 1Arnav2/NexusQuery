"""
document_ingester.py
Converts PDF, TXT, and HTTP URL sources into text chunks ready for embedding.

Chunking strategy: ~1 KB (≈1000 characters) with 100-char overlap to preserve context
across boundaries — matches the TRD spec of "1kb chunks".
"""

import os
import re
import textwrap
from pathlib import Path
from typing import Generator
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

load_dotenv()

CHUNK_SIZE = 1000       # characters
CHUNK_OVERLAP = 100     # characters of overlap between chunks


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def ingest(source: str, domain_id: str) -> list[dict]:
    """
    Parse a source (file path or URL) and return a list of chunk dicts.

    Each chunk dict:
        {
            "text": str,
            "metadata": {
                "domain_id": str,
                "source": str,
                "chunk_index": int,
                "source_type": "pdf" | "txt" | "url",
            }
        }
    """
    source = source.strip()
    source_type = _detect_source_type(source)

    if source_type == "url":
        raw_text = _fetch_url(source)
    elif source_type == "pdf":
        raw_text = _parse_pdf(source)
    elif source_type == "txt":
        raw_text = _read_text(source)
    else:
        raise ValueError(f"Unsupported source type for: '{source}'")

    chunks = list(_chunk_text(raw_text))
    return [
        {
            "text": chunk,
            "metadata": {
                "domain_id": domain_id,
                "source": source,
                "chunk_index": idx,
                "source_type": source_type,
            },
        }
        for idx, chunk in enumerate(chunks)
    ]


# ---------------------------------------------------------------------------
# Source type detection
# ---------------------------------------------------------------------------

def _detect_source_type(source: str) -> str:
    parsed = urlparse(source)
    if parsed.scheme in ("http", "https"):
        return "url"
    path = Path(source)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return "pdf"
    if suffix in (".txt", ".md", ".rst", ".text", ""):
        return "txt"
    # fallback: try reading as text
    return "txt"


# ---------------------------------------------------------------------------
# PDF parsing (tries pypdf; LlamaParse if key present)
# ---------------------------------------------------------------------------

def _parse_pdf(path: str) -> str:
    llama_key = os.getenv("LLAMA_CLOUD_API_KEY", "").strip()
    if llama_key:
        try:
            return _parse_pdf_llamaparse(path, llama_key)
        except Exception as e:
            print(f"[Ingester] LlamaParse failed ({e}), falling back to pypdf.")

    return _parse_pdf_pypdf(path)


def _parse_pdf_pypdf(path: str) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        raise ImportError("pypdf not installed. Run: pip install pypdf")

    reader = PdfReader(path)
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text.strip())
    return "\n\n".join(pages)


def _parse_pdf_llamaparse(path: str, api_key: str) -> str:
    """
    Minimal LlamaParse integration via REST API.
    Uploads the PDF and retrieves the parsed Markdown text.
    """
    import time

    upload_url = "https://api.cloud.llamaindex.ai/api/parsing/upload"
    headers = {"Authorization": f"Bearer {api_key}"}

    with open(path, "rb") as f:
        response = requests.post(
            upload_url,
            headers=headers,
            files={"file": (Path(path).name, f, "application/pdf")},
        )
    response.raise_for_status()
    job_id = response.json()["id"]

    # Poll for completion
    status_url = f"https://api.cloud.llamaindex.ai/api/parsing/job/{job_id}"
    for _ in range(30):  # max 30 polls × 2s = 60s
        time.sleep(2)
        status_resp = requests.get(status_url, headers=headers)
        status_resp.raise_for_status()
        if status_resp.json().get("status") == "SUCCESS":
            break
    else:
        raise TimeoutError("LlamaParse job did not complete within 60 seconds.")

    result_url = f"https://api.cloud.llamaindex.ai/api/parsing/job/{job_id}/result/markdown"
    result_resp = requests.get(result_url, headers=headers)
    result_resp.raise_for_status()
    return result_resp.json().get("markdown", "")


# ---------------------------------------------------------------------------
# Plain text / markdown reading
# ---------------------------------------------------------------------------

def _read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


# ---------------------------------------------------------------------------
# URL fetching (simple HTML → text strip)
# ---------------------------------------------------------------------------

def _fetch_url(url: str) -> str:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (compatible; NexusQuery/1.0; +https://github.com/nexusquery)"
        )
    }
    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()

    content_type = resp.headers.get("content-type", "")
    if "pdf" in content_type:
        # Save to temp file and parse as PDF
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(resp.content)
            tmp_path = tmp.name
        return _parse_pdf(tmp_path)

    # Strip HTML tags
    text = re.sub(r"<[^>]+>", " ", resp.text)
    text = re.sub(r"&[a-z]+;", " ", text)   # HTML entities
    text = re.sub(r"\s+", " ", text)
    return text.strip()


# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------

def _chunk_text(text: str) -> Generator[str, None, None]:
    """
    Yield overlapping chunks of ~CHUNK_SIZE characters.
    Attempts to split on sentence boundaries when possible.
    """
    text = text.strip()
    if not text:
        return

    start = 0
    while start < len(text):
        end = start + CHUNK_SIZE

        if end >= len(text):
            yield text[start:].strip()
            break

        # Try to find a sentence-ending punctuation close to the chunk boundary
        split_at = end
        for punct in (".\n", ".\t", ". ", "!\n", "? ", "\n\n"):
            idx = text.rfind(punct, start + CHUNK_SIZE // 2, end)
            if idx != -1:
                split_at = idx + len(punct)
                break

        chunk = text[start:split_at].strip()
        if chunk:
            yield chunk

        # Move start forward, keeping overlap
        start = split_at - CHUNK_OVERLAP
        if start <= 0:
            start = split_at
