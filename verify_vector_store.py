"""
verify_vector_store.py
Standalone script to verify ChromaDB namespace isolation.
Run with: python verify_vector_store.py

ChromaDB 1.5.x has an ONNX DLL issue in pytest on Windows,
so this test runs as a plain script instead.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from nexusquery.core.vector_store import VectorStore, FallbackEmbeddingFunction
import chromadb


def test_isolation():
    # Use EphemeralClient + FallbackEmbeddingFunction (no ONNX, no disk)
    store = VectorStore.__new__(VectorStore)
    store._client = chromadb.EphemeralClient()
    store._embedding_fn = FallbackEmbeddingFunction()

    def make_chunk(domain_id, text, idx):
        return {
            "text": text,
            "metadata": {
                "domain_id": domain_id,
                "source": f"{domain_id}.txt",
                "chunk_index": idx,
                "source_type": "txt",
            },
        }

    # Insert mutual fund content
    fund_chunks = [
        make_chunk("mutual_fund", "SIP helps with rupee cost averaging in equity markets.", 0),
        make_chunk("mutual_fund", "NAV is calculated daily for all open-ended schemes.", 1),
    ]
    store.upsert_documents("mutual_fund", fund_chunks)

    # Insert legal content
    legal_chunks = [
        make_chunk("legal_ns", "Section 27 governs restraint of trade in Indian contracts.", 0),
        make_chunk("legal_ns", "A void agreement has no legal effect ab initio.", 1),
    ]
    store.upsert_documents("legal_ns", legal_chunks)

    # Query legal namespace — must NOT find mutual fund content
    legal_results = store.query("legal_ns", "restraint of trade", top_k=5)
    legal_texts = " ".join(r["text"] for r in legal_results)

    assert "SIP" not in legal_texts, "ISOLATION FAIL: Mutual Fund content leaked into legal namespace!"
    assert "NAV" not in legal_texts, "ISOLATION FAIL: Mutual Fund content leaked into legal namespace!"

    # Query mutual fund namespace — must NOT find legal content
    fund_results = store.query("mutual_fund", "SIP investment", top_k=5)
    fund_texts = " ".join(r["text"] for r in fund_results)

    assert "Section 27" not in fund_texts, "ISOLATION FAIL: Legal content leaked into mutual fund namespace!"

    # Empty namespace returns empty
    empty = store.query("nonexistent", "anything", top_k=5)
    assert empty == [], "Expected empty list for non-existent namespace"

    # Collection count
    store.upsert_documents("count_ns", [make_chunk("count_ns", "test chunk", 0)])
    assert store.collection_count("count_ns") == 1

    print("✅ All vector store isolation tests PASSED")


if __name__ == "__main__":
    test_isolation()
