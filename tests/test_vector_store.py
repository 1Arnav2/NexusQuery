"""tests/test_vector_store.py — Tests namespace isolation in ChromaDB.

Uses EphemeralClient (in-memory) to avoid Windows ONNX/DLL crash in pytest.
"""

import pytest
import chromadb
from nexusquery.core.vector_store import VectorStore, FallbackEmbeddingFunction


@pytest.fixture
def vs():
    """VectorStore backed by an in-memory EphemeralClient — no disk, no ONNX."""
    store = VectorStore.__new__(VectorStore)
    store._client = chromadb.EphemeralClient()
    store._embedding_fn = FallbackEmbeddingFunction()
    return store


def _make_chunks(domain_id: str, texts: list[str]) -> list[dict]:
    return [
        {
            "text": t,
            "metadata": {
                "domain_id": domain_id,
                "source": f"{domain_id}_source.txt",
                "chunk_index": i,
                "source_type": "txt",
            },
        }
        for i, t in enumerate(texts)
    ]


def test_upsert_and_query(vs):
    chunks = _make_chunks("fund_ns", ["ELSS has a 3-year lock-in period under Section 80C."])
    count = vs.upsert_documents("fund_ns", chunks)
    assert count == 1

    results = vs.query("fund_ns", "What is ELSS lock-in?", top_k=5)
    assert len(results) == 1
    assert "ELSS" in results[0]["text"]


def test_namespace_isolation(vs):
    """Core isolation test: mutual fund docs must not appear in legal queries."""
    fund_chunks = _make_chunks("mutual_fund", [
        "SIP helps investors with rupee cost averaging in equity markets.",
        "NAV is calculated daily for all open-ended schemes.",
    ])
    legal_chunks = _make_chunks("legal_ns", [
        "Section 27 of the Indian Contract Act governs restraint of trade.",
        "A void agreement has no legal effect ab initio.",
    ])

    vs.upsert_documents("mutual_fund", fund_chunks)
    vs.upsert_documents("legal_ns", legal_chunks)

    # Query the legal namespace
    legal_results = vs.query("legal_ns", "contract restraint of trade", top_k=5)
    legal_texts = " ".join(r["text"] for r in legal_results)

    # Must NOT find mutual fund content in legal query
    assert "SIP" not in legal_texts
    assert "NAV" not in legal_texts

    # Must find legal content
    assert "contract" in legal_texts.lower() or "void" in legal_texts.lower()


def test_empty_namespace_returns_empty(vs):
    results = vs.query("non_existent_ns", "anything", top_k=5)
    assert results == []


def test_collection_count(vs):
    assert vs.collection_count("ns_z") == 0
    chunks = _make_chunks("ns_z", ["chunk one", "chunk two"])
    vs.upsert_documents("ns_z", chunks)
    assert vs.collection_count("ns_z") == 2
