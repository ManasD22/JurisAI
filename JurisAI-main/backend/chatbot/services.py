"""
Legal Advisor service — contextual, history-aware RAG flow.

Pipeline:
    1. Retrieve  -> pull candidate references from Indian Kanoon + offline KB
    2. History   -> load prior conversation turns from the session
    3. Generate  -> send full conversation history + context to Gemini
    4. Error     -> return the EXACT Gemini error instead of silently falling back

Response shape (success):
    {"answer": str, "citations": list, "references": list, "provider": str}

Response shape (Gemini failure — for display to user):
    {"error": str, "provider": "offline"}
"""

from __future__ import annotations

import logging

from django.conf import settings

from common.llm import active_provider, chat, get_last_error, is_available
from common.retrieval import retrieve_kb_entries
from .knowledge_base import GENERIC_FALLBACK
from .prompts import CONTEXT_PROMPT_TEMPLATE, LEGAL_SYSTEM_PROMPT

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Live retrieval from Indian Kanoon
# ---------------------------------------------------------------------------

def fetch_legal_references(query: str, limit: int = 5) -> list[dict]:
    """Best-effort live retrieval of case references from Indian Kanoon."""
    if not getattr(settings, "ENABLE_WEB_RETRIEVAL", False):
        return []

    try:
        import requests
        from bs4 import BeautifulSoup

        url = f"https://indiankanoon.org/search/?formInput={requests.utils.quote(query)}"
        headers = {"User-Agent": "Mozilla/5.0 (JurisAI Legal Advisor 2.0)"}
        resp = requests.get(url, headers=headers, timeout=8)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")
        references = []
        for item in soup.select(".result_title")[:limit]:
            anchor = item.find("a")
            if not anchor:
                continue
            href = anchor.get("href", "")
            references.append({
                "title": item.get_text(strip=True),
                "link": "https://indiankanoon.org" + href if href.startswith("/") else href,
            })
        logger.info("Indian Kanoon returned %d references for query: %s", len(references), query[:50])
        return references
    except Exception as exc:
        logger.info("Indian Kanoon retrieval unavailable: %s", exc)
        return []


# ---------------------------------------------------------------------------
# Offline fallback (used ONLY when no LLM is configured at all)
# ---------------------------------------------------------------------------

def _offline_answer(query: str) -> dict:
    """Compose an answer purely from the offline knowledge base."""
    entries = retrieve_kb_entries(query)
    if not entries:
        return {
            "answer": GENERIC_FALLBACK["answer"],
            "citations": GENERIC_FALLBACK["citations"],
        }

    paragraphs = [e["answer"] for e in entries]
    citations = []
    seen = set()
    for e in entries:
        for c in e["citations"]:
            key = c["title"]
            if key not in seen:
                seen.add(key)
                citations.append(c)

    return {"answer": "\n\n".join(paragraphs), "citations": citations}


# ---------------------------------------------------------------------------
# Context building
# ---------------------------------------------------------------------------

def _build_context(query: str, references: list) -> str:
    """Assemble grounding context from KB entries + retrieved references."""
    blocks = []
    for entry in retrieve_kb_entries(query):
        cite_lines = "; ".join(c["title"] for c in entry["citations"])
        blocks.append(f"{entry['title']}: {entry['answer']} (Authorities: {cite_lines})")
    for ref in references:
        blocks.append(f"Case reference: {ref['title']} ({ref['link']})")
    return "\n\n".join(blocks)


# ---------------------------------------------------------------------------
# History formatting
# ---------------------------------------------------------------------------

def _history_to_messages(history: list[dict]) -> list[dict]:
    """
    Convert stored ChatMessage records (or plain dicts) into the canonical
    multi-turn messages format for the LLM: [{role, content}, ...].
    """
    messages = []
    for turn in history or []:
        role = turn.get("role", "user")
        content = turn.get("content", "")
        if not content:
            continue
        # Normalise stored role names
        if role in ("assistant", "bot"):
            role = "assistant"
        else:
            role = "user"
        messages.append({"role": role, "content": content})
    return messages


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def legal_advice(
    query: str,
    jurisdiction: str | None = None,
    matter_type: str | None = None,
    history: list[dict] | None = None,
) -> dict:
    """
    Top-level entry point for the Legal Advisor chatbot.

    Parameters
    ----------
    query       : The current user question.
    jurisdiction: Optional jurisdiction hint (for context only).
    matter_type : Optional matter type hint (for context only).
    history     : List of prior turns [{role, content}, ...] in chronological order.

    Returns
    -------
    A dict with keys: answer, citations, references, provider (success)
    OR: error, provider (when Gemini is configured but fails)
    """
    query = (query or "").strip()
    if not query:
        return {
            "answer": "Please enter a legal question to get started.",
            "citations": [],
            "references": [],
            "provider": active_provider(),
        }

    # If no LLM is configured at all, go offline immediately (not an error state)
    if not is_available():
        offline = _offline_answer(query)
        return {
            "answer": offline["answer"],
            "citations": offline["citations"],
            "references": [],
            "provider": "offline",
        }

    # ---------- Retrieval ----------
    references = fetch_legal_references(query)
    context = _build_context(query, references)

    # ---------- Build metadata header ----------
    meta_parts = []
    if jurisdiction:
        meta_parts.append(f"Jurisdiction: {jurisdiction}")
    if matter_type:
        meta_parts.append(f"Matter type: {matter_type}")
    meta_line = (" | ".join(meta_parts) + "\n\n") if meta_parts else ""

    # ---------- Build user prompt for current turn ----------
    current_prompt = CONTEXT_PROMPT_TEMPLATE.format(
        meta=meta_line,
        context=context if context else "(No specific provisions found in the knowledge base — answer from general Indian law knowledge.)",
        query=query,
    )

    # ---------- Assemble multi-turn messages ----------
    # Format: [prior turns..., current user turn]
    messages = _history_to_messages(history)
    messages.append({"role": "user", "content": current_prompt})

    logger.debug(
        "Sending %d message(s) to Gemini (history=%d turns)",
        len(messages),
        len(messages) - 1,
    )

    # ---------- Call LLM ----------
    answer = chat(
        messages,
        system=LEGAL_SYSTEM_PROMPT,
        max_tokens=1500,
        temperature=0.2,
    )

    # ---------- Handle LLM failure (return exact error, never silent fallback) ----------
    if not answer:
        error_reason = get_last_error() or "Gemini returned an empty response."
        logger.error("Gemini failed for query '%s': %s", query[:60], error_reason)
        return {
            "error": error_reason,
            "provider": "gemini",
        }

    # ---------- Success ----------
    # Pull citations from the KB entries that matched this query
    kb_entries = retrieve_kb_entries(query)
    citations = []
    seen = set()
    for e in kb_entries:
        for c in e["citations"]:
            if c["title"] not in seen:
                seen.add(c["title"])
                citations.append(c)

    return {
        "answer": answer,
        "citations": citations,
        "references": references,
        "provider": active_provider(),
    }
