"""
agent.py
Top-level Agentic Loop — orchestrates all components for a single query.

Flow:
  PersonaEngine → RAGEngine → ConfidenceRouter → (RLMEngine if needed) → response
"""

import os
from dataclasses import dataclass, field
from typing import Callable, Optional

from nexusquery.core.confidence_router import ConfidenceRouter
from nexusquery.core.document_ingester import ingest
from nexusquery.core.namespace_manager import NamespaceManager
from nexusquery.core.persona_engine import PersonaEngine
from nexusquery.core.rag_engine import RAGEngine
from nexusquery.core.rlm_engine import RLMEngine
from nexusquery.core.vector_store import VectorStore


@dataclass
class AgentResponse:
    """A fully resolved response from the agent."""
    answer: str
    mode: str                         # "rag" | "rlm" | "guidance"
    confidence: str                   # "high" | "low" | "n/a"
    sources: list[dict] = field(default_factory=list)
    rlm_iterations: int = 0
    routing_reason: str = ""


class NexusAgent:
    """
    The central orchestrator. One instance per active session.
    Maintains conversation history and the active namespace.
    """

    def __init__(self):
        self._ns_manager = NamespaceManager()
        self._vs = VectorStore()
        self._persona_engine = PersonaEngine()
        self._rag = RAGEngine(vs=self._vs)
        self._rlm = RLMEngine(vs=self._vs)
        self._router = ConfidenceRouter()

        self._active_config: Optional[dict] = None
        self._conversation_history: list[dict] = []

    # ------------------------------------------------------------------
    # Namespace management
    # ------------------------------------------------------------------

    def load_namespace(self, domain_id: str) -> dict:
        """Switch the active namespace. Returns the config."""
        config = self._ns_manager.load_namespace(domain_id)
        self._active_config = config
        self._conversation_history = []  # reset history on switch
        return config

    def create_namespace(
        self,
        domain_id: str,
        persona: str,
        response_format: str,
        namespace: Optional[str] = None,
        description: str = "",
    ) -> dict:
        config = self._ns_manager.create_namespace(
            domain_id=domain_id,
            persona=persona,
            response_format=response_format,
            namespace=namespace,
            description=description,
        )
        self._active_config = config
        self._conversation_history = []
        return config

    def ingest_source(self, source: str, progress_cb: Optional[Callable] = None) -> int:
        """
        Ingest a document (PDF/TXT/URL) into the active namespace.

        Args:
            source:      File path or URL string.
            progress_cb: Optional callback(str) for progress messages.

        Returns:
            Number of chunks ingested.
        """
        if not self._active_config:
            raise RuntimeError("No active namespace. Call load_namespace() first.")

        domain_id = self._active_config["domain_id"]

        if progress_cb:
            progress_cb(f"Parsing source: {source}")

        chunks = ingest(source, domain_id)

        if progress_cb:
            progress_cb(f"Embedding {len(chunks)} chunks into namespace '{domain_id}'...")

        count = self._vs.upsert_documents(domain_id, chunks)
        self._ns_manager.update_document_count(domain_id, delta=count)

        if progress_cb:
            progress_cb(f"✅ Ingested {count} chunks from: {source}")

        return count

    # ------------------------------------------------------------------
    # Query
    # ------------------------------------------------------------------

    def query(
        self,
        user_input: str,
        on_rlm_iteration: Optional[Callable] = None,
    ) -> AgentResponse:
        """
        Process a user query against the active namespace.

        Args:
            user_input:        Raw user text (may start with '!deep').
            on_rlm_iteration:  Callback(iteration: int, status: str) for live RLM progress.

        Returns:
            AgentResponse with the final answer and metadata.
        """
        if not self._active_config:
            return AgentResponse(
                answer="No namespace is active. Please create or load a namespace first.",
                mode="guidance",
                confidence="n/a",
                routing_reason="no_namespace",
            )

        # Detect manual deep override
        force_deep = False
        query_text = user_input.strip()
        if query_text.lower().startswith("!deep "):
            force_deep = True
            query_text = query_text[6:].strip()

        domain_id = self._active_config["domain_id"]
        chunk_count = self._vs.collection_count(domain_id)

        # Short-circuit: no documents ingested yet
        if chunk_count == 0:
            return AgentResponse(
                answer=(
                    "This namespace has no documents yet. "
                    "Use '!ingest <path_or_url>' to add knowledge to this domain."
                ),
                mode="guidance",
                confidence="n/a",
                routing_reason="no_documents",
            )

        # --- RAG pass ---
        rag_result = self._rag.query(
            namespace_config=self._active_config,
            user_query=query_text,
            conversation_history=self._conversation_history,
        )

        # --- Routing decision ---
        escalate, reason = self._router.should_escalate(
            rag_result=rag_result,
            force_deep=force_deep,
            chunk_count=chunk_count,
        )

        if not escalate:
            # 80% path — return RAG answer
            self._append_history("user", user_input)
            self._append_history("model", rag_result.answer)

            return AgentResponse(
                answer=rag_result.answer,
                mode="rag",
                confidence=rag_result.confidence,
                sources=rag_result.sources,
                routing_reason=reason,
            )

        # 20% path — RLM
        rlm_result = self._rlm.query(
            namespace_config=self._active_config,
            user_query=query_text,
            initial_chunks=rag_result.chunks,
            on_iteration=on_rlm_iteration,
        )

        self._append_history("user", user_input)
        self._append_history("model", rlm_result.answer)

        return AgentResponse(
            answer=rlm_result.answer,
            mode="rlm",
            confidence="high",  # RLM always delivers its best synthesis
            sources=rlm_result.sources,
            rlm_iterations=rlm_result.iterations,
            routing_reason=reason,
        )

    # ------------------------------------------------------------------
    # Accessors
    # ------------------------------------------------------------------

    @property
    def active_config(self) -> Optional[dict]:
        return self._active_config

    def list_namespaces(self) -> list[dict]:
        return self._ns_manager.list_namespaces()

    def namespace_exists(self, domain_id: str) -> bool:
        return self._ns_manager.namespace_exists(domain_id)

    def delete_namespace(self, domain_id: str) -> None:
        self._ns_manager.delete_namespace(domain_id)
        self._vs.delete_collection(domain_id)
        if self._active_config and self._active_config["domain_id"] == domain_id:
            self._active_config = None

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _append_history(self, role: str, text: str) -> None:
        self._conversation_history.append({"role": role, "content": text})

        # Keep last 20 turns (10 user + 10 model) to manage token usage
        if len(self._conversation_history) > 20:
            self._conversation_history = self._conversation_history[-20:]
