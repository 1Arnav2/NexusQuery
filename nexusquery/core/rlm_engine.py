"""
rlm_engine.py
Recursive Language Model engine — the 20% deep-reasoning path.

Uses llm_client.chat() for backend-agnostic LLM calls (Gemini or Ollama).
"""

import re

from nexusquery.core import llm_client
from nexusquery.core.persona_engine import PersonaEngine
from nexusquery.core.vector_store import VectorStore

import os
MAX_RLM_DEPTH = int(os.getenv("MAX_RLM_DEPTH", "3"))

persona_engine = PersonaEngine()


class RLMResult:
    def __init__(self, answer: str, iterations: int, reasoning_trace: list[str], sources: list[dict]):
        self.answer = answer
        self.iterations = iterations
        self.reasoning_trace = reasoning_trace
        self.sources = sources


class RLMEngine:
    def __init__(self, vs: VectorStore = None):
        self._vs = vs or VectorStore()

    def query(
        self,
        namespace_config: dict,
        user_query: str,
        initial_chunks: list[dict] = None,
        on_iteration=None,
    ) -> RLMResult:
        domain_id = namespace_config["domain_id"]
        system_prompt = persona_engine.build_system_prompt(namespace_config)

        all_chunks = list(initial_chunks or [])
        all_sources: set[str] = set()
        reasoning_trace: list[str] = []
        cumulative_context = ""

        for depth in range(1, MAX_RLM_DEPTH + 1):
            if on_iteration:
                on_iteration(depth, f"Iteration {depth}/{MAX_RLM_DEPTH}: broadening search...")

            k = 10 * depth
            new_chunks = self._vs.query_broad(domain_id, user_query, top_k=k)
            all_chunks = _deduplicate(all_chunks + new_chunks)

            for c in all_chunks:
                src = c.get("metadata", {}).get("source", "")
                if src:
                    all_sources.add(src)

            context_block = persona_engine.build_context_block(all_chunks)
            candidate = self._verify(system_prompt, context_block, user_query, depth)
            _, confidence = _parse_confidence(candidate)
            clean = _strip_confidence(candidate)
            reasoning_trace.append(f"[Iteration {depth}] {clean[:300]}...")

            if on_iteration:
                on_iteration(depth, f"Iteration {depth} confidence: {confidence.upper()}")

            if confidence == "high":
                if on_iteration:
                    on_iteration(depth, "High confidence — synthesising final answer.")
                final = self._synthesise(system_prompt, context_block, user_query, reasoning_trace)
                return RLMResult(
                    answer=_strip_confidence(final),
                    iterations=depth,
                    reasoning_trace=reasoning_trace,
                    sources=[{"source": s} for s in sorted(all_sources)],
                )

            if depth < MAX_RLM_DEPTH:
                sub_queries = self._sub_queries(system_prompt, user_query, clean)
                if on_iteration:
                    on_iteration(depth, f"Spawning {len(sub_queries)} sub-queries...")
                for sq in sub_queries:
                    sub_chunks = self._vs.query(domain_id, sq, top_k=5)
                    all_chunks = _deduplicate(all_chunks + sub_chunks)

            cumulative_context = persona_engine.build_context_block(all_chunks)

        if on_iteration:
            on_iteration(MAX_RLM_DEPTH, "Max depth — synthesising best answer.")

        final = self._synthesise(system_prompt, cumulative_context, user_query, reasoning_trace)
        return RLMResult(
            answer=_strip_confidence(final),
            iterations=MAX_RLM_DEPTH,
            reasoning_trace=reasoning_trace,
            sources=[{"source": s} for s in sorted(all_sources)],
        )

    def _verify(self, system_prompt, context, query, depth) -> str:
        prompt = (
            f"{context}\n\n"
            f"[RLM Iteration {depth}] Answer using ONLY the context above. "
            f"If insufficient, say so.\n\nQuestion: {query}"
        )
        return llm_client.chat(system_prompt=system_prompt, user_message=prompt)

    def _sub_queries(self, system_prompt, original, partial) -> list[str]:
        prompt = (
            f"Original: {original}\nPartial answer: {partial}\n\n"
            f"Generate 2-3 focused sub-questions to fill gaps. "
            f"Output ONLY the questions, one per line, no numbering."
        )
        raw = llm_client.chat(system_prompt=system_prompt, user_message=prompt)
        return [l.strip() for l in raw.splitlines() if l.strip()][:3]

    def _synthesise(self, system_prompt, context, query, trace) -> str:
        trace_text = "\n".join(trace)
        prompt = (
            f"{context}\n\n[Reasoning trace]\n{trace_text}\n\n"
            f"Provide a final comprehensive answer to: {query}"
        )
        return llm_client.chat(system_prompt=system_prompt, user_message=prompt)


def _deduplicate(chunks):
    seen, unique = set(), []
    for c in chunks:
        m = c.get("metadata", {})
        cid = f"{m.get('source','')}::{m.get('chunk_index','')}"
        if cid not in seen:
            seen.add(cid)
            unique.append(c)
    return unique


def _parse_confidence(text):
    for line in reversed(text.strip().splitlines()):
        m = re.match(r"^CONFIDENCE:\s*(HIGH|LOW)$", line.strip(), re.IGNORECASE)
        if m:
            return text, m.group(1).lower()
    return text, "low"


def _strip_confidence(text):
    lines = [l for l in text.strip().splitlines()
             if not re.match(r"^CONFIDENCE:\s*(HIGH|LOW)$", l.strip(), re.IGNORECASE)]
    return "\n".join(lines).strip()
