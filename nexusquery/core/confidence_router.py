"""
confidence_router.py
Decision gate: given a RAGResult, decide whether to return it (80% path)
or escalate to the RLM engine (20% path).

Routing rules (in priority order):
  1. Manual override (!deep prefix) → always RLM
  2. No documents ingested          → short-circuit with guidance message
  3. RAGResult.confidence == "high" → return RAG answer
  4. RAGResult.confidence == "low"  → escalate to RLM
"""

from nexusquery.core.rag_engine import RAGResult


class ConfidenceRouter:
    """
    Routes between the RAG (80%) and RLM (20%) reasoning paths.
    """

    def should_escalate(
        self,
        rag_result: RAGResult,
        force_deep: bool = False,
        chunk_count: int = -1,
    ) -> tuple[bool, str]:
        """
        Determine if the query should escalate to RLM.

        Args:
            rag_result:   The result from RAGEngine.
            force_deep:   True if user prefixed the query with '!deep'.
            chunk_count:  Number of docs in the namespace (-1 = unknown).

        Returns:
            (escalate: bool, reason: str)
        """
        # 0. Empty knowledge base
        if chunk_count == 0:
            return False, "no_documents"

        # 1. Manual override
        if force_deep:
            return True, "manual_override"

        # 2. Confidence signal from RAG
        if rag_result.confidence == "high":
            return False, "high_confidence"

        return True, "low_confidence"

    def explain(self, escalate: bool, reason: str) -> str:
        """Return a short human-readable explanation for UI display."""
        messages = {
            "no_documents":    "⚠️  No documents in this namespace yet. Please ingest some docs first.",
            "manual_override": "🔬 Deep mode activated — running Recursive RLM analysis...",
            "high_confidence": "✅ Standard RAG — high-confidence answer retrieved.",
            "low_confidence":  "🔄 Low confidence detected — escalating to RLM deep analysis...",
        }
        return messages.get(reason, "")
