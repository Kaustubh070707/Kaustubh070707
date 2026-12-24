"""Policy text parsing into structured, citable coverage rules."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field


PERILS = (
    "accidental damage",
    "mechanical failure",
    "electrical failure",
    "theft",
    "loss",
    "cosmetic damage",
    "intentional damage",
    "water damage",
    "screen crack",
    "battery failure",
    "shipping damage",
    "manufacturing defect",
)


@dataclass
class Clause:
    clause_id: str
    text: str
    kind: str


@dataclass
class PolicyRules:
    policy_id: str
    covered_perils: list[str] = field(default_factory=list)
    excluded_perils: list[str] = field(default_factory=list)
    deductible: float = 0.0
    payout_cap: float | None = None
    claim_window_days: int | None = None
    required_evidence: list[str] = field(default_factory=list)
    clauses: list[Clause] = field(default_factory=list)
    parse_warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    def clause_for(self, peril: str, kind: str) -> Clause | None:
        for clause in self.clauses:
            if clause.kind == kind and peril in clause.text.lower():
                return clause
        return None


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.;])\s+|\n+", text.strip())
    return [p.strip(" .;") for p in parts if p.strip(" .;")]


def _money(patterns: list[str], text: str) -> float | None:
    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            return float(match.group(1).replace(",", ""))
    return None


def parse_policy(policy_id: str, text: str) -> PolicyRules:
    """Parse manufacturer / plan terms into deterministic coverage rules.

    The parser is intentionally conservative: anything it cannot extract is
    recorded as a parse warning so downstream decisioning can pause instead
    of guessing.
    """
    rules = PolicyRules(policy_id=policy_id)
    lowered = text.lower()

    for index, sentence in enumerate(_sentences(text), start=1):
        low = sentence.lower()
        if any(word in low for word in ("exclude", "excluded", "not covered", "does not cover")):
            kind = "exclusion"
        elif any(word in low for word in ("cover", "covered", "protection includes", "includes")):
            kind = "coverage"
        elif "evidence" in low or "invoice" in low or "photo" in low:
            kind = "evidence"
        elif "deductible" in low or "cap" in low or "limit" in low:
            kind = "limit"
        elif "days" in low or "window" in low or "term" in low:
            kind = "window"
        else:
            kind = "general"
        rules.clauses.append(Clause(f"C{index}", sentence, kind))

        for peril in PERILS:
            if peril not in low:
                continue
            if kind == "exclusion":
                if peril not in rules.excluded_perils:
                    rules.excluded_perils.append(peril)
            elif kind == "coverage":
                if peril not in rules.covered_perils:
                    rules.covered_perils.append(peril)

    # An exclusion always wins over a coverage mention for the same peril.
    rules.covered_perils = [p for p in rules.covered_perils if p not in rules.excluded_perils]

    deductible = _money(
        [r"deductible(?:\s+(?:of|is))?\s*\$?\s*([\d,]+(?:\.\d+)?)",
         r"\$\s*([\d,]+(?:\.\d+)?)\s+deductible"],
        text,
    )
    if deductible is not None:
        rules.deductible = deductible

    rules.payout_cap = _money(
        [r"(?:payout cap|coverage limit|maximum payout|max payout)(?:\s+(?:of|is))?\s*\$?\s*([\d,]+(?:\.\d+)?)",
         r"up to\s*\$\s*([\d,]+(?:\.\d+)?)"],
        text,
    )

    window = re.search(r"(?:claim window|coverage term|term)(?:\s+(?:of|is))?\s*(\d+)\s*days", lowered)
    if window:
        rules.claim_window_days = int(window.group(1))

    evidence_terms = {
        "invoice": "invoice",
        "photo": "damage_photo",
        "photograph": "damage_photo",
        "police report": "police_report",
        "repair estimate": "repair_estimate",
        "serial number": "serial_number",
    }
    for term, canonical in evidence_terms.items():
        if term in lowered and canonical not in rules.required_evidence:
            # Only treat as required when the surrounding text demands it.
            for sentence in _sentences(text):
                low = sentence.lower()
                if term in low and any(w in low for w in ("require", "must", "provide", "submit", "evidence")):
                    rules.required_evidence.append(canonical)
                    break

    if not rules.covered_perils:
        rules.parse_warnings.append("no covered perils extracted")
    if rules.payout_cap is None:
        rules.parse_warnings.append("no payout cap extracted")
    if rules.claim_window_days is None:
        rules.parse_warnings.append("no claim window extracted")
    return rules
