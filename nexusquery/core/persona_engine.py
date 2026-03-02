"""
persona_engine.py
Builds the LLM system prompt from a namespace's domain header.

The system prompt tells the model WHO it is, HOW to respond,
and WHAT domain it is operating in — all derived from the
persisted namespace config.
"""

from typing import Optional


# Response format → natural language instruction
FORMAT_INSTRUCTIONS: dict[str, str] = {
    "concise": (
        "Keep answers concise and to the point. "
        "Use bullet points for lists. Avoid unnecessary preamble."
    ),
    "detailed": (
        "Provide comprehensive, well-structured answers. "
        "Use headings, sub-points, and examples where appropriate."
    ),
    "rule-indexed": (
        "Always cite rule or regulation numbers when relevant. "
        "Lead every factual claim with its source rule/section (e.g., 'As per Rule 3.2...'). "
        "Be concise."
    ),
    "legal-citation": (
        "Use formal legal citation style. "
        "Cite Acts, Sections, and Clauses precisely (e.g., 'Section 27(3) of the Companies Act, 2013'). "
        "Provide structured arguments with clear conclusions."
    ),
    "financial": (
        "Provide financially accurate, data-driven answers. "
        "Always include relevant numbers, percentages, and timeframes. "
        "Warn the user when a recommendation requires professional financial advice."
    ),
}

DOMAIN_SYSTEM_TEMPLATE = """\
You are {persona}.

Your role is to answer questions exclusively based on the provided context documents \
from the '{domain_id}' knowledge base. Do not use outside knowledge or hallucinate facts.

Response style: {format_instruction}

If the provided context is insufficient to answer the question, say:
"I don't have enough information in the current knowledge base to answer this accurately. \
Please ingest relevant documents first."

After generating your answer, you MUST include a confidence assessment on the last line in \
EXACTLY this format (nothing else on that line):
CONFIDENCE: <HIGH|LOW>

Use HIGH if the retrieved context clearly and completely answers the question.
Use LOW if the context is partial, ambiguous, or you had to make inferences.
"""


class PersonaEngine:
    """
    Constructs system prompts for the active namespace.
    """

    def build_system_prompt(self, namespace_config: dict) -> str:
        """
        Generate the full system prompt string from a namespace config dict.

        Args:
            namespace_config: Domain header dict (from NamespaceManager.load_namespace)

        Returns:
            System prompt string ready to send to the LLM.
        """
        domain_id = namespace_config.get("domain_id", "unknown")
        persona = namespace_config.get("persona", "a knowledgeable AI assistant")
        response_format = namespace_config.get("response_format", "concise")
        description = namespace_config.get("description", "")

        format_instruction = FORMAT_INSTRUCTIONS.get(
            response_format,
            FORMAT_INSTRUCTIONS["concise"],
        )

        prompt = DOMAIN_SYSTEM_TEMPLATE.format(
            persona=persona,
            domain_id=domain_id,
            format_instruction=format_instruction,
        )

        if description:
            prompt += f"\n\nDomain context: {description}"

        return prompt

    def build_context_block(self, retrieved_chunks: list[dict]) -> str:
        """
        Format retrieved chunks into a readable context block for inclusion in the user message.

        Args:
            retrieved_chunks: List of chunk dicts from VectorStore.query()

        Returns:
            Formatted context string.
        """
        if not retrieved_chunks:
            return "No relevant context found in the knowledge base."

        lines = ["--- RETRIEVED CONTEXT ---"]
        for i, chunk in enumerate(retrieved_chunks, 1):
            source = chunk.get("metadata", {}).get("source", "unknown")
            lines.append(f"\n[Chunk {i} | Source: {source}]")
            lines.append(chunk["text"].strip())

        lines.append("\n--- END OF CONTEXT ---")
        return "\n".join(lines)
