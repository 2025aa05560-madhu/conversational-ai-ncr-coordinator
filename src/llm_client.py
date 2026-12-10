"""Optional LLM fallback for intent classification (Member 2 – NLU).

The bot works fully without an LLM. If ``LLM_API_KEY`` is set and the
``openai`` package is installed, unknown messages are sent to an
OpenAI-compatible chat endpoint (OpenAI, Azure, Groq, Ollama, vLLM ...)
and the model picks one intent label.

Environment variables (see .env.example):
    LLM_API_KEY    key for the endpoint (any non-empty value for Ollama)
    LLM_MODEL      e.g. gpt-4o-mini, llama3.1:8b       (default gpt-4o-mini)
    LLM_BASE_URL   e.g. http://localhost:11434/v1     (default: OpenAI)

Any error (no network, bad key, odd reply) returns None, so the caller
falls back to asking the user to rephrase. The model never writes data.
"""

from __future__ import annotations

import os
from typing import Optional


class LLMIntentClassifier:
    def __init__(self, api_key: str, model: str, base_url: Optional[str] = None, timeout: float = 10):
        from openai import OpenAI  # imported lazily: optional dependency

        self.model = model
        self.client = OpenAI(api_key=api_key, base_url=base_url or None, timeout=timeout)
        self.last_error: Optional[str] = None

    def classify(self, text: str, intents: dict) -> Optional[str]:
        options = "\n".join(f"- {k}: {v}" for k, v in intents.items())
        prompt = (
            "You label messages sent to a construction-site NCR (non-conformance report) assistant.\n"
            f"Choose exactly one intent from this list:\n{options}\n\n"
            f"Message: {text!r}\n\nReply with the intent label only."
        )
        try:
            reply = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                max_tokens=10,
            )
            label = (reply.choices[0].message.content or "").strip().lower().strip(".`'\" ")
            self.last_error = None
            return label if label in intents else None
        except Exception as exc:  # network, auth, rate limit ...
            self.last_error = str(exc)
            return None


def load_env_file(path: str = ".env") -> None:
    """Minimal .env reader (KEY=VALUE lines). Existing environment values win."""
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    except OSError:
        pass


def get_llm_from_env() -> Optional[LLMIntentClassifier]:
    """Return a classifier if configured, else None (rule-based only)."""
    key = os.getenv("LLM_API_KEY", "").strip()
    if not key:
        return None
    try:
        return LLMIntentClassifier(
            api_key=key,
            model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
            base_url=os.getenv("LLM_BASE_URL") or None,
        )
    except ImportError:
        return None
