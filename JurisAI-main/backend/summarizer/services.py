"""
Document summarization service — multi-mode support.

Modes
-----
short        : 2-3 sentence overview
medium       : summary + key clauses
detailed     : full analysis (risks, obligations, rights, deadlines)
bullets      : bullet point summary
key_clauses  : clause-by-clause extraction with risk level
legal_risks  : focused risk analysis
obligations  : obligations and rights per party
deadlines    : all dates and deadlines

Uses Gemini when available; falls back to offline extractive summarizer.
"""

from __future__ import annotations

import json
import logging

from common.llm import active_provider, chat, get_last_error

from .extraction import (
    extract_dates,
    extract_parties,
    extractive_summary,
    guess_title,
)

# Import prompts from the central module
from chatbot.prompts import SUMMARY_MODE_PROMPTS, SUMMARY_SYSTEM_BASE

logger = logging.getLogger(__name__)

VALID_MODES = set(SUMMARY_MODE_PROMPTS.keys())


def summarize_document(text: str, filename: str = "", mode: str = "detailed") -> dict:
    """
    Summarize a legal document.

    Parameters
    ----------
    text     : Extracted plain text from the document
    filename : Original file name (used for title guessing)
    mode     : Summarization mode — one of the VALID_MODES keys

    Returns
    -------
    Rich dict with title, parties, dates, summary and mode-specific fields.
    """
    text = (text or "").strip()
    mode = mode if mode in VALID_MODES else "detailed"

    if not text:
        return _empty_result(filename, mode)

    llm_result = _summarize_with_llm(text, filename, mode)
    if llm_result is not None:
        return llm_result

    # ---- Offline extractive fallback ----------------------------------------
    dates = extract_dates(text)
    print("DATES FOUND:", dates)
    base = {
        "title": guess_title(text, filename),
        "parties": extract_parties(text),
        "effective_date": dates[0] if dates else "",
        "termination_date": dates[1] if len(dates) > 1 else "",
        "summary": extractive_summary(text, max_sentences=8),
        "provider": "offline",
        "mode": mode,
        "llm_error": get_last_error(),
    }
    # Add empty mode-specific fields so frontend doesn't break
    _add_empty_mode_fields(base, mode)
    return base


def _summarize_with_llm(text: str, filename: str, mode: str) -> dict | None:
    import json
    mode_instruction = SUMMARY_MODE_PROMPTS.get(mode, SUMMARY_MODE_PROMPTS["detailed"])
    system = f"{SUMMARY_SYSTEM_BASE}\n\n{mode_instruction}"

    prompt = (
        f"Document file name: {filename or 'unknown'}\n\n"
        f"Document text (truncated to 7000 chars):\n{text[:7000]}"
    )

    raw = chat(prompt, system=system, max_tokens=8000, temperature=0.15)
    if not raw:
        logger.warning("LLM summarization failed: %s", get_last_error())
        return None

    data = _parse_json(raw)
    if data is None:
        # Model replied but not as JSON — treat whole reply as the summary text
        logger.info("Summarizer LLM returned non-JSON; using as raw summary text")
        return {
            "title": guess_title(text, filename),
            "parties": extract_parties(text),
            "effective_date": "",
            "termination_date": "",
            "summary": raw.strip(),
            "provider": active_provider(),
            "mode": mode,
        }
    
    import json

    summary = data.get("summary", "")

    if isinstance(summary, dict):
        summary = summary.get("summary", str(summary))

    if isinstance(summary, str):
        try:
            nested = json.loads(summary)
            if isinstance(nested, dict) and "summary" in nested:
                summary = nested["summary"]
        except Exception:
            pass
    # Ensure core fields are always present
    result = {
        "title": data.get("title") or guess_title(text, filename),
        "parties": data.get("parties") or extract_parties(text),
        "effective_date": data.get("effective_date", ""),
        "termination_date": data.get("termination_date", ""),
        "summary": summary,
        "provider": active_provider(),
        "mode": mode,
    }

    # Copy mode-specific extra fields
    for field in (
        "bullet_points",
        "key_clauses",
        "legal_risks",
        "obligations",
        "rights",
        "deadlines",
    ):
        if field in data:
            result[field] = data[field]

    return result


def answer_question(context: str, question: str) -> dict:
    """Answer a follow-up question about a document's text."""
    question = (question or "").strip()
    if not question:
        return {"answer": "Please enter a question.", "provider": active_provider()}

    context = (context or "").strip()
    prompt = (
        "Answer the question using ONLY the document text below. "
        "If the answer is not present in the document, clearly say so.\n\n"
        f"Document:\n{context[:6000]}\n\nQuestion: {question}"
    )
    answer = chat(
        prompt,
        system=(
            "You are a precise Indian legal document assistant. "
            "Be concise and quote the relevant clause or term. "
            "If asked about an Indian law provision, also cite the relevant section."
        ),
        max_tokens=600,
        temperature=0.1,
    )

    if answer:
        return {"answer": answer, "provider": active_provider()}

    # Offline fallback: keyword-based answer
    return {"answer": _keyword_answer(context, question), "provider": "offline"}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _empty_result(filename: str, mode: str) -> dict:
    base = {
        "title": guess_title("", filename),
        "parties": [],
        "effective_date": "",
        "termination_date": "",
        "summary": "No readable text could be extracted from this document.",
        "provider": "offline",
        "mode": mode,
    }
    _add_empty_mode_fields(base, mode)
    return base


def _add_empty_mode_fields(result: dict, mode: str):
    """Ensure mode-specific fields are present so the frontend doesn't break."""
    defaults = {
        "bullet_points": [],
        "key_clauses": [],
        "legal_risks": [],
        "obligations": [],
        "rights": [],
        "deadlines": [],
    }
    if mode == "bullets":
        result.setdefault("bullet_points", [])
    elif mode == "key_clauses":
        result.setdefault("key_clauses", [])
    elif mode == "legal_risks":
        result.setdefault("legal_risks", [])
    elif mode == "obligations":
        result.setdefault("obligations", [])
        result.setdefault("rights", [])
    elif mode == "deadlines":
        result.setdefault("deadlines", [])
    elif mode == "detailed":
        for k in ("key_clauses", "legal_risks", "obligations", "rights", "deadlines"):
            result.setdefault(k, [])


def _keyword_answer(context: str, question: str) -> str:
    from .extraction import WORD_RE, split_sentences

    q_words = {w for w in WORD_RE.findall(question.lower()) if len(w) > 3}
    best = []
    for sentence in split_sentences(context):
        overlap = sum(1 for w in WORD_RE.findall(sentence.lower()) if w in q_words)
        if overlap:
            best.append((overlap, sentence))
    if not best:
        return (
            "I could not find a direct answer in the document with offline search. "
            "Configure a Gemini API key for richer answers."
        )
    best.sort(key=lambda x: x[0], reverse=True)
    return " ".join(s for _, s in best[:3])


def _parse_json(raw: str) -> dict | None:
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        raw = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(raw[start: end + 1])
    except Exception:
        return None
