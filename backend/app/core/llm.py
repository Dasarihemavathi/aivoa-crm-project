"""
Thin wrapper around the Groq API.

We default to `gemma2-9b-it` (fast + cheap, good for structured extraction),
and fall back to `llama-3.3-70b-versatile` for tasks that need more reasoning
(e.g. deciding which tool to call next, or writing a nuanced follow-up plan).
"""
import json
import logging
from typing import Optional

from groq import Groq

from app.core.config import settings

logger = logging.getLogger("llm")

_client: Optional[Groq] = None


def get_client() -> Groq:
    global _client
    if _client is None:
        _client = Groq(api_key=settings.groq_api_key)
    return _client


def chat_complete(prompt: str, system: str = "", model: Optional[str] = None,
                   json_mode: bool = False, temperature: float = 0.2) -> str:
    """
    Single-turn completion helper used by LangGraph tool nodes.
    Falls back to the larger model if the primary model errors out.
    """
    client = get_client()
    chosen_model = model or settings.groq_primary_model

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    kwargs = {}
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    try:
        resp = client.chat.completions.create(
            model=chosen_model,
            messages=messages,
            temperature=temperature,
            **kwargs,
        )
        return resp.choices[0].message.content
    except Exception as e:  # noqa: BLE001
        logger.warning("Primary model %s failed (%s); retrying with fallback", chosen_model, e)
        resp = client.chat.completions.create(
            model=settings.groq_fallback_model,
            messages=messages,
            temperature=temperature,
            **kwargs,
        )
        return resp.choices[0].message.content


def extract_json(text: str) -> dict:
    """Best-effort JSON parsing; strips markdown fences if the model added them."""
    cleaned = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        logger.warning("Could not parse JSON from LLM output: %s", cleaned[:200])
        return {}
