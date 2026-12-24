from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .models import Span, Transcript

DEFAULT_APPROVED_DRUGS = (
    "Cardivane",
    "Neurozil",
    "Pulmora",
    "Glycemet",
    "Oncovia",
    "Dermalis",
    "Renovax",
    "Hepatrol",
)

# Capitalised product-like tokens that are not ordinary sentence starters.
_CANDIDATE_RE = re.compile(r"\b[A-Z][a-z]{4,}(?:[A-Z][a-z]+)?\b")
_COMMON_WORDS = {
    "Agent",
    "Caller",
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "January",
    "February",
    "March",
    "April",
    "August",
    "September",
    "October",
    "November",
    "December",
}


@dataclass
class DrugNameFinding:
    mention: str
    status: str  # approved | sound_alike_review | unknown_review
    matched_approved_name: str | None
    similarity: float
    evidence: Span

    def to_dict(self) -> dict[str, Any]:
        return {
            "mention": self.mention,
            "status": self.status,
            "matched_approved_name": self.matched_approved_name,
            "similarity": round(self.similarity, 3),
            "evidence": self.evidence.to_dict(),
        }


def load_approved_drugs(path: str | Path | None = None) -> tuple[str, ...]:
    if path is None:
        return DEFAULT_APPROVED_DRUGS
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    values = payload.get("approved_drug_names", payload) if isinstance(payload, dict) else payload
    return tuple(str(value) for value in values)


def check_drug_names(
    transcript: Transcript,
    approved_names: tuple[str, ...] = DEFAULT_APPROVED_DRUGS,
) -> list[DrugNameFinding]:
    approved_by_lower = {name.lower(): name for name in approved_names}
    findings: list[DrugNameFinding] = []
    seen: set[tuple[str, int]] = set()

    for match in _CANDIDATE_RE.finditer(transcript.text):
        mention = match.group(0)
        if mention in _COMMON_WORDS:
            continue
        key = (mention.lower(), match.start())
        if key in seen:
            continue
        seen.add(key)
        span = Span(match.start(), match.end(), mention)

        exact = approved_by_lower.get(mention.lower())
        if exact:
            findings.append(DrugNameFinding(mention, "approved", exact, 1.0, span))
            continue

        close = difflib.get_close_matches(mention, approved_names, n=1, cutoff=0.72)
        if close:
            similarity = difflib.SequenceMatcher(None, mention.lower(), close[0].lower()).ratio()
            findings.append(
                DrugNameFinding(mention, "sound_alike_review", close[0], similarity, span)
            )
        elif _looks_like_product_mention(transcript.text, match.start(), match.end()):
            findings.append(DrugNameFinding(mention, "unknown_review", None, 0.0, span))

    return findings


def _looks_like_product_mention(text: str, start: int, end: int) -> bool:
    window = text[max(0, start - 45) : min(len(text), end + 45)].lower()
    cues = ("taking", "prescribed", "dose", "dosage", "tablet", "medicine", "drug", "therapy", "mg")
    return any(cue in window for cue in cues)
