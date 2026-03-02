"""
llm_client.py
Thin abstraction layer over LLM backends: Gemini or Ollama.

Controlled by LLM_PROVIDER in .env:
  LLM_PROVIDER=gemini   → Uses Google Gemini API (requires GEMINI_API_KEY)
  LLM_PROVIDER=ollama   → Uses local Ollama server (no API key needed)
"""

import os

from dotenv import load_dotenv

load_dotenv()

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").lower()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")


def chat(
    system_prompt: str,
    user_message: str,
    history: list[dict] = None,
) -> str:
    """
    Send a chat message to the configured LLM and return the text response.

    Args:
        system_prompt:  The system/persona instruction.
        user_message:   The user's message (includes context block).
        history:        Prior turns [{"role": "user"|"assistant", "content": str}]

    Returns:
        The LLM's text response as a plain string.
    """
    if LLM_PROVIDER == "gemini":
        return _gemini_chat(system_prompt, user_message, history or [])
    return _ollama_chat(system_prompt, user_message, history or [])


# ---------------------------------------------------------------------------
# Gemini backend
# ---------------------------------------------------------------------------

def _gemini_chat(system_prompt: str, user_message: str, history: list[dict]) -> str:
    import google.generativeai as genai

    api_key = os.getenv("GEMINI_API_KEY", "")
    if api_key:
        genai.configure(api_key=api_key)

    model = genai.GenerativeModel(
        model_name=GEMINI_MODEL,
        system_instruction=system_prompt,
    )

    # Convert history format: {"role": "user"|"assistant", "content": str}
    # → Gemini format: {"role": "user"|"model", "parts": [str]}
    gemini_history = [
        {
            "role": "model" if turn["role"] == "assistant" else turn["role"],
            "parts": [turn["content"]],
        }
        for turn in history
    ]

    chat_session = model.start_chat(history=gemini_history)
    response = chat_session.send_message(user_message)
    return response.text.strip()


# ---------------------------------------------------------------------------
# Ollama backend
# ---------------------------------------------------------------------------

def _ollama_chat(system_prompt: str, user_message: str, history: list[dict]) -> str:
    import httpx

    try:
        messages = [{"role": "system", "content": system_prompt}]

        # Add prior conversation turns — support both "content" and legacy "parts" formats
        for turn in history:
            content = turn.get("content") or " ".join(turn.get("parts", []))
            role = turn.get("role", "user")
            if role == "model":
                role = "assistant"
            messages.append({"role": role, "content": content})

        messages.append({"role": "user", "content": user_message})

        response = httpx.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json={
                "model": OLLAMA_MODEL,
                "messages": messages,
                "stream": False,
            },
            timeout=120.0,
        )
        response.raise_for_status()
        data = response.json()

        # Handle both standard response and edge cases
        if "message" in data and "content" in data["message"]:
            return data["message"]["content"].strip()
        elif "response" in data:          # some Ollama versions use "response" key
            return data["response"].strip()
        else:
            raise RuntimeError(f"Unexpected Ollama response format: {list(data.keys())}")

    except httpx.ConnectError:
        raise RuntimeError(
            f"Cannot connect to Ollama at {OLLAMA_BASE_URL}. "
            "Is Ollama running? Try: ollama serve"
        )
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"Ollama error: {e}")



def get_embed_fn():
    """Return the configured embedding function for the vector store."""
    if LLM_PROVIDER == "gemini":
        from nexusquery.core.vector_store import GeminiEmbeddingFunction, _GEMINI_API_KEY
        return GeminiEmbeddingFunction(api_key=_GEMINI_API_KEY)
    from nexusquery.core.vector_store import OllamaEmbeddingFunction
    return OllamaEmbeddingFunction()
