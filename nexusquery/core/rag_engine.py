"""
rag_engine.py
Standard RAG pipeline — the 80% path.

Uses llm_client.chat() which supports both Gemini and Ollama backends.
"""

import re
from typing import Optional

from nexusquery.core import llm_client
from nexusquery.core.persona_engine import PersonaEngine
from nexusquery.core.vector_store import VectorStore


persona_engine = PersonaEngine()


class RAGResult:
    """Container for a RAG response."""

    def __init__(self, answer: str, confidence: str, sources: list[dict], chunks: list[dict]):
        self.answer = answer
        self.confidence = confidence
        self.sources = sources
        self.chunks = chunks

    def __repr__(self) -> str:
        return f"RAGResult(confidence={self.confidence!r}, answer[:80]={self.answer[:80]!r})"


class RAGEngine:
    """Standard (RAG) retrieval-augmented generation against a namespace."""

    def __init__(self, vs: VectorStore = None, top_k: int = 5):
        self._vs = vs if vs is not None else VectorStore()
        self._top_k = top_k

    def query(
        self,
        namespace_config: dict,
        user_query: str,
        conversation_history: list[dict] = None,
    ) -> RAGResult:
        domain_id = namespace_config["domain_id"]

        # 1. Retrieve relevant chunks
        chunks = self._vs.query(domain_id, user_query, top_k=self._top_k)

        # 2. Build system prompt + context
        system_prompt = persona_engine.build_system_prompt(namespace_config)
        context_block = persona_engine.build_context_block(chunks)

        # 3. Build the user message
        user_message = f"{context_block}\n\nQuestion: {user_query}"

        # 4. Call LLM (Gemini or Ollama)
        raw_answer = llm_client.chat(
            system_prompt=system_prompt,
            user_message=user_message,
            history=conversation_history or [],
        )

        # 5. Parse confidence tag
        answer, confidence = _parse_confidence(raw_answer)

        # 6. Extract unique sources
        sources = _extract_sources(chunks)

        return RAGResult(
            answer=answer,
            confidence=confidence,
            sources=sources,
            chunks=chunks,
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_confidence(raw_answer: str) -> tuple[str, str]:
    lines = raw_answer.strip().splitlines()
    confidence = "low"
    answer_lines = []
    for line in reversed(lines):
        stripped = line.strip()
        match = re.match(r"^CONFIDENCE:\s*(HIGH|LOW)$", stripped, re.IGNORECASE)
        if match:
            confidence = match.group(1).lower()
            break
        answer_lines.insert(0, line)
    answer = "\n".join(answer_lines).strip() or raw_answer.strip()
    return answer, confidence


def _extract_sources(chunks: list[dict]) -> list[dict]:
    seen = set()
    sources = []
    for chunk in chunks:
        src = chunk.get("metadata", {}).get("source", "unknown")
        if src not in seen:
            seen.add(src)
            sources.append({
                "source": src,
                "type": chunk.get("metadata", {}).get("source_type", ""),
            })
    return sources
