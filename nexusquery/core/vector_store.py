"""
vector_store.py
Pure-Python vector store using numpy + pickle for persistence.

Replaces ChromaDB to avoid Windows ONNX/DLL crash (chromadb 1.5.x bug).
Each namespace is stored as a separate .pkl file in the persist directory.

Embedding: Uses Google Gemini 'text-embedding-004'.
Falls back to a hash-based embedding if the API is unavailable.
"""

import math
import os
import pickle
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

load_dotenv()

CHROMA_PERSIST_PATH = Path(os.getenv("CHROMA_PERSIST_PATH", "data/chroma_db"))
_GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
_LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").lower()
_OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
_OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")


# Dimension of Gemini text-embedding-004 vectors
GEMINI_DIM = 768
HASH_DIM = 768


# ---------------------------------------------------------------------------
# Embedding functions
# ---------------------------------------------------------------------------

class GeminiEmbeddingFunction:
    """
    Embeds text using Gemini. Model resolution is LAZY — on first actual call.
    Falls back to hash-based embedding if all Gemini models fail.
    """

    MODELS = [
        "text-embedding-004",
        "models/text-embedding-004",
        "embedding-001",
        "models/embedding-001",
    ]

    def __init__(self, api_key: str):
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        self._genai = genai
        self._model: str | None = None  # resolved lazily

    def embed(self, texts: list[str]) -> list[list[float]]:
        if self._model is None:
            self._model = self._resolve_model()
        results = []
        for text in texts:
            if self._model == "__fallback__":
                results.append(_hash_embed(text))
                continue
            try:
                resp = self._genai.embed_content(
                    model=self._model,
                    content=text,
                    task_type="retrieval_document",
                )
                results.append(resp["embedding"])
            except Exception as e:
                print(f"[Embedding] Chunk failed ({e}). Using hash fallback.")
                results.append(_hash_embed(text))
        return results

    def embed_query(self, text: str) -> list[float]:
        """Embed a single query string (uses retrieval_query task type)."""
        if self._model is None:
            self._model = self._resolve_model()
        if self._model == "__fallback__":
            return _hash_embed(text)
        try:
            resp = self._genai.embed_content(
                model=self._model,
                content=text,
                task_type="retrieval_query",
            )
            return resp["embedding"]
        except Exception:
            return _hash_embed(text)

    def _resolve_model(self) -> str:
        errors = []
        for model in self.MODELS:
            try:
                self._genai.embed_content(
                    model=model,
                    content="test",
                    task_type="retrieval_document",
                )
                print(f"[Embedding] Using Gemini model: {model}")
                return model
            except Exception as e:
                errors.append(f"{model}: {e}")
        print("[Embedding] WARNING: All Gemini models failed — using hash embeddings.")
        return "__fallback__"


class FallbackEmbeddingFunction:
    """Hash-based embedding for tests (no API key needed)."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [_hash_embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return _hash_embed(text)


def _hash_embed(text: str, dim: int = HASH_DIM) -> list[float]:
    vec = [0.0] * dim
    for ch in text:
        vec[ord(ch) % dim] += 1.0
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


class OllamaEmbeddingFunction:
    """
    Embeds text using Ollama's local embedding endpoint.
    Requires: ollama serve + ollama pull nomic-embed-text
    """

    def __init__(self, base_url: str = None, model: str = None):
        self._base_url = base_url or _OLLAMA_BASE_URL
        self._model = model or _OLLAMA_EMBED_MODEL
        self._dim: int | None = None  # discovered on first call

    def embed(self, texts: list[str]) -> list[list[float]]:
        import httpx
        results = []
        for text in texts:
            try:
                resp = httpx.post(
                    f"{self._base_url}/api/embeddings",
                    json={"model": self._model, "prompt": text},
                    timeout=60.0,
                )
                resp.raise_for_status()
                vec = resp.json()["embedding"]
                if self._dim is None:
                    self._dim = len(vec)
                results.append(vec)
            except Exception as e:
                print(f"[Embedding] Ollama failed ({e}). Using hash fallback.")
                results.append(_hash_embed(text, self._dim or HASH_DIM))
        return results

    def embed_query(self, text: str) -> list[float]:
        return self.embed([text])[0]


def _get_embedding_fn():
    if _LLM_PROVIDER == "ollama":
        return OllamaEmbeddingFunction()
    if _GEMINI_API_KEY:
        return GeminiEmbeddingFunction(api_key=_GEMINI_API_KEY)
    return FallbackEmbeddingFunction()



# ---------------------------------------------------------------------------
# Namespace store — one pickle file per domain_id
# ---------------------------------------------------------------------------

class _NamespaceStore:
    """
    In-memory store for one namespace. Persisted as a .pkl file.
    Structure: { chunk_id: {"text": str, "metadata": dict, "embedding": list[float]} }
    """

    def __init__(self):
        self.chunks: dict[str, dict] = {}

    def upsert(self, chunk_id: str, text: str, metadata: dict, embedding: list[float]):
        self.chunks[chunk_id] = {
            "text": text,
            "metadata": metadata,
            "embedding": embedding,
        }

    def query(self, query_embedding: list[float], top_k: int) -> list[dict]:
        if not self.chunks:
            return []

        scores = []
        q = query_embedding
        q_norm = math.sqrt(sum(x * x for x in q)) or 1.0

        for chunk_id, data in self.chunks.items():
            e = data["embedding"]
            dot = sum(a * b for a, b in zip(q, e))
            e_norm = math.sqrt(sum(x * x for x in e)) or 1.0
            cosine_sim = dot / (q_norm * e_norm)
            scores.append((cosine_sim, chunk_id))

        scores.sort(key=lambda x: -x[0])
        results = []
        for sim, cid in scores[:top_k]:
            d = self.chunks[cid]
            results.append({
                "text": d["text"],
                "metadata": d["metadata"],
                "distance": 1.0 - sim,  # convert similarity to distance
            })
        return results

    def count(self) -> int:
        return len(self.chunks)


# ---------------------------------------------------------------------------
# Public VectorStore
# ---------------------------------------------------------------------------

class VectorStore:
    """
    Manages per-namespace vector collections.
    Each namespace is stored as data/chroma_db/<domain_id>.pkl
    """

    def __init__(self, persist_path: Optional[Path] = None, embedding_fn=None):
        self.persist_path = persist_path or CHROMA_PERSIST_PATH
        self.persist_path.mkdir(parents=True, exist_ok=True)
        self._embedding_fn = embedding_fn or _get_embedding_fn()
        self._cache: dict[str, _NamespaceStore] = {}  # in-memory cache

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    def upsert_documents(self, domain_id: str, chunks: list[dict]) -> int:
        if not chunks:
            return 0

        store = self._load_store(domain_id)

        texts = [c["text"] for c in chunks]
        embeddings = self._embedding_fn.embed(texts)

        for chunk, embedding in zip(chunks, embeddings):
            chunk_id = (
                f"{domain_id}::{chunk['metadata']['source']}::{chunk['metadata']['chunk_index']}"
            )
            store.upsert(
                chunk_id=chunk_id,
                text=chunk["text"],
                metadata={k: str(v) for k, v in chunk["metadata"].items()},
                embedding=embedding,
            )

        self._save_store(domain_id, store)
        return len(chunks)

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    def query(self, domain_id: str, query_text: str, top_k: int = 5) -> list[dict]:
        store = self._load_store(domain_id)
        if store.count() == 0:
            return []
        query_embedding = self._embedding_fn.embed_query(query_text)
        return store.query(query_embedding, top_k=min(top_k, store.count()))

    def query_broad(self, domain_id: str, query_text: str, top_k: int = 20) -> list[dict]:
        return self.query(domain_id, query_text, top_k=top_k)

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------

    def collection_count(self, domain_id: str) -> int:
        return self._load_store(domain_id).count()

    def delete_collection(self, domain_id: str) -> None:
        path = self._store_path(domain_id)
        if path.exists():
            path.unlink()
        self._cache.pop(domain_id, None)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _store_path(self, domain_id: str) -> Path:
        safe = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in domain_id)
        return self.persist_path / f"{safe}.pkl"

    def _load_store(self, domain_id: str) -> _NamespaceStore:
        if domain_id in self._cache:
            return self._cache[domain_id]
        path = self._store_path(domain_id)
        if path.exists():
            with open(path, "rb") as f:
                store = pickle.load(f)
        else:
            store = _NamespaceStore()
        self._cache[domain_id] = store
        return store

    def _save_store(self, domain_id: str, store: _NamespaceStore) -> None:
        path = self._store_path(domain_id)
        with open(path, "wb") as f:
            pickle.dump(store, f)
        self._cache[domain_id] = store


