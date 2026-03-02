"""tests/test_ingester.py — Unit tests for document_ingester (no network/LLM needed)."""

import pytest
from nexusquery.core.document_ingester import ingest, _chunk_text, _detect_source_type


def test_detect_url():
    assert _detect_source_type("https://example.com/doc") == "url"
    assert _detect_source_type("http://sebi.gov.in/regulation.pdf") == "url"


def test_detect_pdf():
    assert _detect_source_type("/some/path/rulebook.pdf") == "pdf"


def test_detect_txt():
    assert _detect_source_type("knowledge.txt") == "txt"
    assert _detect_source_type("notes.md") == "txt"


def test_chunk_text_basic():
    text = "Hello world. " * 200  # ~2600 chars
    chunks = list(_chunk_text(text))
    assert len(chunks) >= 2
    for chunk in chunks:
        assert len(chunk) <= 1200  # allow some slack for sentence boundary split


def test_chunk_text_empty():
    chunks = list(_chunk_text(""))
    assert chunks == []


def test_chunk_text_short():
    text = "Short text."
    chunks = list(_chunk_text(text))
    assert len(chunks) == 1
    assert chunks[0] == "Short text."


def test_ingest_txt(tmp_path):
    sample = tmp_path / "sample.txt"
    sample.write_text("NAV stands for Net Asset Value. " * 50, encoding="utf-8")

    result = ingest(str(sample), domain_id="test_domain")
    assert len(result) > 0
    assert result[0]["metadata"]["domain_id"] == "test_domain"
    assert result[0]["metadata"]["source_type"] == "txt"
    assert "text" in result[0]
    assert len(result[0]["text"]) > 0
