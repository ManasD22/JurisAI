"""
AI-driven clause analysis for JurisAI's Clause Verification screen.

Uses the Gemini model to identify problematic clauses with:
- Clause number / type
- Severity (HIGH RISK / INCONSISTENT / MEDIUM / LOW)
- Issue type (Payment, Termination, Jurisdiction, etc.)
- Problem description
- Legal reference (Indian Act / Section)
- Suggested rewrite

Falls back to rule-based analysis when the LLM is unavailable.
"""

from __future__ import annotations

import json
import logging
import re

from common.llm import active_provider, chat, get_last_error

logger = logging.getLogger(__name__)

# Import the richer system prompt from the central prompts module
from chatbot.prompts import CLAUSE_ANALYSIS_SYSTEM


# ---------------------------------------------------------------------------
# Clause counting utility
# ---------------------------------------------------------------------------

def count_clauses(text: str) -> int:
    """Estimate the number of clauses/sections in a contract."""
    if not text:
        return 0
    numbered = re.findall(r"(?m)^\s*(?:\d{1,2}|[ivxlc]{1,4})[.)]\s+\S", text)
    headings = re.findall(r"(?i)\bclause\s+\d", text)
    count = max(len(numbered), len(headings))
    return count if count else max(1, len(re.findall(r"(?m)\n\s*\n", text)))


# ---------------------------------------------------------------------------
# AI flagging
# ---------------------------------------------------------------------------

def ai_flag_clauses(text: str) -> dict | None:
    """Ask Gemini to identify flagged clauses. Returns dict or None on failure."""
    truncated = text[:7000]  # Gemini context window headroom
    raw = chat(
        f"Contract text:\n{truncated}",
        system=CLAUSE_ANALYSIS_SYSTEM,
        max_tokens=2000,
        temperature=0.15,
    )

    if not raw:
        error = get_last_error()
        logger.warning("Clause AI analysis failed: %s", error)
        return None

    data = _parse_json(raw)
    if not data or "flagged_clauses" not in data:
        logger.warning("Clause AI returned non-JSON response: %s", raw[:200])
        return None

    # Ensure all required fields exist in each clause
    normalised = []
    for fc in data.get("flagged_clauses", []):
        normalised.append({
            "clause_number": fc.get("clause_number", "N/A"),
            "clause_type": fc.get("clause_type", "General"),
            "title": fc.get("title", "Unnamed Clause"),
            "severity": fc.get("severity", "MEDIUM"),
            "issue_type": fc.get("issue_type", fc.get("clause_type", "General Issue")),
            "problem": fc.get("problem", fc.get("loophole", "")),
            "reason": fc.get("reason", ""),
            "legal_reference": fc.get("legal_reference", ""),
            "suggested_rewrite": fc.get("suggested_rewrite", fc.get("corrected_version", "")),
            # Legacy fields kept for backward compatibility with old frontend
            "loophole": fc.get("problem", fc.get("loophole", "")),
            "corrected_version": fc.get("suggested_rewrite", fc.get("corrected_version", "")),
        })

    data["flagged_clauses"] = normalised
    return data


# ---------------------------------------------------------------------------
# Offline rule-based fallback
# ---------------------------------------------------------------------------

SEVERITY_WEIGHT = {"HIGH RISK": 35, "INCONSISTENT": 20, "MEDIUM": 15, "LOW": 5}


def offline_flag_clauses(rule_result: dict, text: str) -> list[dict]:
    """Build flagged clauses from the rule-based verifier output."""
    flagged = []
    missing = rule_result.get("missing_clauses", []) or []
    recs = rule_result.get("recommendations", []) or []

    # Map missing clause names to issue types and legal references
    ISSUE_MAP = {
        "Termination Clause": ("Termination Issue", "Section 73, Indian Contract Act, 1872"),
        "Payment / Consideration": ("Payment Issue", "Section 2(d), Indian Contract Act, 1872"),
        "Governing Law": ("Jurisdiction Issue", "Code of Civil Procedure, 1908"),
        "Dispute Resolution": ("Arbitration Issue", "Arbitration and Conciliation Act, 1996"),
        "Confidentiality": ("Confidentiality Issue", "Information Technology Act, 2000 / Contract Act, 1872"),
        "Parties / Definitions": ("Missing Clause", "Section 2, Indian Contract Act, 1872"),
        "Term / Duration": ("Missing Clause", "Indian Contract Act, 1872"),
    }

    for idx, clause in enumerate(missing):
        suggestion = recs[idx] if idx < len(recs) else f"Add a clearly worded '{clause}' clause."
        issue_type, legal_ref = ISSUE_MAP.get(clause, ("Missing Clause", "Indian Contract Act, 1872"))

        flagged.append({
            "clause_number": f"{idx + 1}",
            "clause_type": clause,
            "title": f"Missing: {clause}",
            "severity": "HIGH RISK" if idx == 0 else "INCONSISTENT",
            "issue_type": issue_type,
            "problem": (
                f"The document appears to be missing or under-specifies the '{clause}'. "
                "This creates ambiguity and exposes the parties to disputes."
            ),
            "reason": f"Under Indian contract law, absence of a '{clause}' provision can render the agreement unenforceable or subject to adverse interpretation.",
            "legal_reference": legal_ref,
            "suggested_rewrite": suggestion,
            # Legacy compatibility
            "loophole": f"The document appears to be missing or under-specifies the '{clause}'.",
            "corrected_version": suggestion,
        })

    if not flagged:
        flagged.append({
            "clause_number": "General",
            "clause_type": "General Review",
            "title": "General Review",
            "severity": "LOW",
            "issue_type": "General",
            "problem": "No critical issues were detected by the offline rule-based scan.",
            "reason": "The document contains the standard mandatory clauses.",
            "legal_reference": "Indian Contract Act, 1872",
            "suggested_rewrite": "Configure a Gemini API key for a detailed AI-powered clause-by-clause review.",
            "loophole": "No critical issues detected.",
            "corrected_version": "Enable AI analysis for detailed review.",
        })

    return flagged


# ---------------------------------------------------------------------------
# Risk score computation
# ---------------------------------------------------------------------------

def compute_risk_score(rule_result: dict, flagged: list) -> int:
    verified = len(rule_result.get("verified_clauses", []) or [])
    missing = len(rule_result.get("missing_clauses", []) or [])
    total = max(verified + missing, 1)

    base = (missing / total) * 50
    severity_bonus = sum(SEVERITY_WEIGHT.get(f.get("severity", "LOW"), 5) for f in flagged)
    score = base + min(severity_bonus, 60)
    return int(max(0, min(95, round(score))))


def risk_level_from_score(score: int) -> str:
    if score >= 66:
        return "HIGH"
    if score >= 33:
        return "MEDIUM"
    return "LOW"


# ---------------------------------------------------------------------------
# Main analysis pipeline
# ---------------------------------------------------------------------------

def analyze_clauses(text: str, rule_result: dict, document_title: str = "") -> dict:
    """Combine rule-based + AI analysis into the Clause Verification UI response shape."""
    ai = ai_flag_clauses(text)
    llm_error = get_last_error() if not ai else ""

    if ai:
        flagged = ai.get("flagged_clauses", [])
        clause_count = ai.get("clause_count") or count_clauses(text)
        provider = active_provider()
        summary = ai.get("risk_summary") or ai.get("summary", "")
        ai_risk_score = ai.get("risk_score")
    else:
        flagged = offline_flag_clauses(rule_result, text)
        clause_count = count_clauses(text)
        provider = "offline"
        summary = (
            f"AI analysis unavailable ({llm_error}). "
            "Showing rule-based analysis only."
        ) if llm_error else ""
        ai_risk_score = None

    # Use AI-provided risk score if available, else compute from rules
    risk_score = ai_risk_score if ai_risk_score is not None else compute_risk_score(rule_result, flagged)
    risk_score = int(max(0, min(95, risk_score)))

    return {
        "document_title": document_title or rule_result.get("document_title", "Document"),
        "document_type": rule_result.get("document_type", "Unknown"),
        "risk_score": risk_score,
        "risk_level": risk_level_from_score(risk_score),
        "clause_count": clause_count,
        "flagged_clauses": flagged,
        "verified_clauses": rule_result.get("verified_clauses", []),
        "missing_clauses": rule_result.get("missing_clauses", []),
        "recommendations": rule_result.get("recommendations", []),
        "summary": summary,
        "provider": provider,
        "llm_error": llm_error,
    }


# ---------------------------------------------------------------------------
# JSON parsing utility
# ---------------------------------------------------------------------------

def _parse_json(raw: str) -> dict | None:
    raw = raw.strip()
    # Strip markdown code fences if present
    if raw.startswith("```"):
        lines = raw.split("\n")
        # Remove first and last fence lines
        raw = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(raw[start: end + 1])
    except Exception:
        return None
