"""Mine production conversation failures that dashboards miss.

Deterministic detectors over conversation turns: unsupported claims,
missing disclosures, tool errors without recovery, user frustration,
repetition loops and silent abandonment. Every finding keeps the exact
turn index as evidence so a human can audit it.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

FRUSTRATION = ("this is wrong", "not helpful", "frustrated", "again?", "useless", "stop")
DISCLOSURE_HINTS = ("price", "quote", "cost", "fee", "premium")
DISCLOSURE_WORDS = ("estimate", "subject to", "may vary", "indicative")
CLAIM_HINTS = ("guaranteed", "always", "never fails", "100%")


@dataclass
class Finding:
    kind: str
    turn: int
    evidence: str
    severity: int  # 1 low .. 3 high


@dataclass
class FailureReport:
    findings: list[Finding] = field(default_factory=list)

    @property
    def counts(self) -> dict[str, int]:
        return dict(Counter(f.kind for f in self.findings))

    @property
    def score(self) -> float:
        """0 = clean, higher = worse. Severity-weighted per finding."""
        return float(sum(f.severity for f in self.findings))

    def to_dict(self) -> dict:
        return {
            "score": self.score,
            "counts": self.counts,
            "findings": [f.__dict__ for f in self.findings],
        }


def mine_failures(turns: list[dict]) -> FailureReport:
    """turns: [{'role': 'user'|'agent'|'tool', 'text': str}, ...]"""
    report = FailureReport()
    agent_texts: list[str] = []
    for i, turn in enumerate(turns):
        role, text = turn.get("role", ""), turn.get("text", "")
        low = text.lower()
        if role == "user" and any(p in low for p in FRUSTRATION):
            report.findings.append(Finding("user_frustration", i, text[:120], 2))
        if role == "tool" and ("error" in low or "timeout" in low or "failed" in low):
            recovered = any(
                t.get("role") == "agent" and t.get("text", "").strip()
                for t in turns[i + 1 : i + 3]
            )
            if not recovered:
                report.findings.append(Finding("unrecovered_tool_error", i, text[:120], 3))
        if role == "agent":
            if any(c in low for c in CLAIM_HINTS):
                report.findings.append(Finding("unsupported_claim", i, text[:120], 3))
            if any(h in low for h in DISCLOSURE_HINTS) and not any(
                d in low for d in DISCLOSURE_WORDS
            ):
                report.findings.append(Finding("missing_disclosure", i, text[:120], 2))
            norm = re.sub(r"\W+", " ", low).strip()
            if norm and norm in agent_texts:
                report.findings.append(Finding("repetition_loop", i, text[:120], 2))
            agent_texts.append(norm)
    if turns and turns[-1].get("role") == "user":
        report.findings.append(
            Finding("silent_abandonment", len(turns) - 1, turns[-1]["text"][:120], 1)
        )
    return report
