"""
Pluggable LLM service for JurisAI.

A single, provider-agnostic entry point used by every AI feature
(Legal Advisor, summarization, document drafting, clause analysis).

Design goals
------------
* Works with **Google Gemini** (free tier), **OpenAI**, or **Anthropic** when an
  API key is configured.
* Selects a provider automatically (`LLM_PROVIDER=auto`) based on which key is
  present, or can be pinned (`gemini` / `openai` / `anthropic` / `offline`).
* When Gemini is configured but a call fails, returns the *exact* error string so
  callers can surface it to the user instead of silently falling back to stale
  offline responses.
* Supports multi-turn conversation history for contextual chatbot responses.

Usage
-----
    from common.llm import chat, is_available, chat_error

    answer = chat(
        messages=[
            {"role": "user", "content": "Explain Article 21."},
            {"role": "assistant", "content": "Article 21 guarantees..."},
            {"role": "user", "content": "Can it be violated?"},
        ],
        system="You are a careful Indian legal assistant.",
    )
    if answer is None:
        error = chat_error(...)  # get the actual error reason
"""

from __future__ import annotations

import logging

from django.conf import settings

logger = logging.getLogger(__name__)

# Thread-local storage for the last error encountered during an LLM call.
_last_error: str = ""


def _resolve_provider() -> str | None:
    """Return the active provider name, or ``None`` for offline mode."""
    provider = (getattr(settings, "LLM_PROVIDER", "auto") or "auto").lower()
    has_gemini = bool(getattr(settings, "GEMINI_API_KEY", "").strip())
    has_openai = bool(getattr(settings, "OPENAI_API_KEY", "").strip())
    has_anthropic = bool(getattr(settings, "ANTHROPIC_API_KEY", "").strip())

    if provider == "offline":
        return None
    if provider in {"gemini", "google"}:
        return "gemini" if has_gemini else None
    if provider == "openai":
        return "openai" if has_openai else None
    if provider == "anthropic":
        return "anthropic" if has_anthropic else None

    # auto: prefer Gemini (free tier), then Anthropic, then OpenAI, else offline.
    if has_gemini:
        return "gemini"
    if has_anthropic:
        return "anthropic"
    if has_openai:
        return "openai"
    return None


def is_available() -> bool:
    """True when a real LLM provider is configured and importable."""
    return _resolve_provider() is not None


def active_provider() -> str:
    """Human-readable provider label (``offline`` when no key is set)."""
    return _resolve_provider() or "offline"


def get_last_error() -> str:
    """Return the most recent LLM error message (empty string if no error)."""
    return _last_error


def _set_error(msg: str):
    global _last_error
    _last_error = msg
    logger.error("LLM Error: %s", msg)


def _clear_error():
    global _last_error
    _last_error = ""


# ---------------------------------------------------------------------------
# Message normalisation helpers
# ---------------------------------------------------------------------------

def _messages_from_prompt(prompt_or_messages) -> list[dict]:
    """Normalise a string or message-list into the canonical list format."""
    if isinstance(prompt_or_messages, str):
        return [{"role": "user", "content": prompt_or_messages}]
    return list(prompt_or_messages)


def _flatten_for_gemini(messages: list[dict]) -> list[dict]:
    """
    Convert our canonical {role, content} list into the format expected by the
    google-genai SDK: role must be 'user' or 'model'.
    """
    converted = []
    for m in messages:
        role = m.get("role", "user")
        content = m.get("content", "")
        if role in {"assistant", "bot"}:
            role = "model"
        elif role not in {"user", "model"}:
            role = "user"
        converted.append({"role": role, "parts": [{"text": content}]})
    return converted


# ---------------------------------------------------------------------------
# Provider adapters
# ---------------------------------------------------------------------------

def _call_gemini(messages: list[dict], system: str | None, max_tokens: int, temperature: float) -> str | None:
    """
    Call Google Gemini via the google-genai SDK.

    Reads the API key from ``settings.GEMINI_API_KEY`` — NEVER from a hardcoded
    string. Uses multi-turn conversation history when multiple messages are provided.
    """
    api_key = getattr(settings, "GEMINI_API_KEY", "").strip()
    if not api_key:
        _set_error("GEMINI_API_KEY is not set in .env / settings. Please add it.")
        return None

    model_name = getattr(settings, "GEMINI_MODEL", "gemini-2.5-flash")
    system_instruction = system or (
        "You are JurisAI, an expert AI legal assistant specialising in Indian law."
    )

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)

        logger.info("Calling Gemini model: %s with %d message(s)", model_name, len(messages))

        # Build conversation history for multi-turn support
        gemini_contents = _flatten_for_gemini(messages)

        response = client.models.generate_content(
            model=model_name,
            contents=gemini_contents,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                max_output_tokens=max_tokens,
                temperature=temperature,
            ),
        )

        text = (getattr(response, "text", "") or "").strip()
        if not text:
            _set_error("Gemini returned an empty response. The model may have blocked the content.")
            return None

        _clear_error()
        logger.info("Gemini responded successfully (%d chars)", len(text))
        return text

    except ImportError:
        _set_error(
            "google-genai package is not installed. Run: pip install google-genai"
        )
        return None

    except Exception as exc:
        error_msg = str(exc)
        # Provide user-friendly messages for common errors
        if "API_KEY_INVALID" in error_msg or "API key not valid" in error_msg:
            error_msg = "Gemini API key is invalid. Please check your .env file and get a valid key from https://aistudio.google.com/apikey"
        elif "quota" in error_msg.lower() or "RESOURCE_EXHAUSTED" in error_msg:
            error_msg = f"Gemini quota exceeded: {error_msg}"
        elif "PERMISSION_DENIED" in error_msg:
            error_msg = f"Gemini permission denied: {error_msg}"
        elif "timeout" in error_msg.lower():
            error_msg = f"Gemini request timed out: {error_msg}"
        else:
            error_msg = f"Gemini call failed: {error_msg}"

        _set_error(error_msg)
        return None


def _call_openai(messages: list[dict], system: str | None, max_tokens: int, temperature: float) -> str | None:
    api_key = getattr(settings, "OPENAI_API_KEY", "").strip()
    if not api_key:
        _set_error("OPENAI_API_KEY is not set.")
        return None

    try:
        from openai import OpenAI
    except ImportError:
        _set_error("openai package not installed. Run: pip install openai")
        return None

    try:
        client = OpenAI(api_key=api_key)
        payload = []
        if system:
            payload.append({"role": "system", "content": system})
        payload.extend(messages)

        response = client.chat.completions.create(
            model=getattr(settings, "OPENAI_MODEL", "gpt-4o-mini"),
            messages=payload,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        text = (response.choices[0].message.content or "").strip()
        _clear_error()
        return text
    except Exception as exc:
        _set_error(f"OpenAI call failed: {exc}")
        return None


def _call_anthropic(messages: list[dict], system: str | None, max_tokens: int, temperature: float) -> str | None:
    api_key = getattr(settings, "ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        _set_error("ANTHROPIC_API_KEY is not set.")
        return None

    try:
        import anthropic
    except ImportError:
        _set_error("anthropic package not installed. Run: pip install anthropic")
        return None

    try:
        client = anthropic.Anthropic(api_key=api_key)
        response = client.messages.create(
            model=getattr(settings, "ANTHROPIC_MODEL", "claude-haiku-4-5"),
            max_tokens=max_tokens,
            temperature=temperature,
            system=system or "You are a helpful assistant.",
            messages=messages,
        )
        parts = [block.text for block in response.content if getattr(block, "type", "") == "text"]
        text = "".join(parts).strip()
        _clear_error()
        return text
    except Exception as exc:
        _set_error(f"Anthropic call failed: {exc}")
        return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def chat(
    prompt_or_messages,
    system: str | None = None,
    max_tokens: int = 8000,
    temperature: float = 0.3,
) -> str | None:
    """
    Send a chat request to the active provider.

    ``prompt_or_messages`` may be a plain string (treated as a single user
    message) or a list of ``{"role": ..., "content": ...}`` dicts. Multi-turn
    history is fully supported — pass the full conversation list.

    Returns the model's text response, or ``None`` if no provider is available
    or the request failed. When ``None`` is returned, call ``get_last_error()``
    to retrieve the exact failure reason.
    """
    provider = _resolve_provider()
    if provider is None:
        _set_error("No LLM provider configured. Set GEMINI_API_KEY in your .env file.")
        return None

    messages = _messages_from_prompt(prompt_or_messages)

    if provider == "gemini":
        return _call_gemini(messages, system, max_tokens, temperature)
    if provider == "anthropic":
        return _call_anthropic(messages, system, max_tokens, temperature)
    return _call_openai(messages, system, max_tokens, temperature)
