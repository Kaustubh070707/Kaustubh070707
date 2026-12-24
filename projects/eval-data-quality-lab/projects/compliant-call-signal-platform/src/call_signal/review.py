from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .drug_names import DrugNameFinding
from .extraction import Extraction
from .grounding import Claim


@dataclass
class ReviewDecision:
    required: bool
    priority: str
    score: int
    reasons: list[str]
    queue: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "required": self.required,
            "priority": self.priority,
            "score": self.score,
            "reasons": self.reasons,
            "queue": self.queue,
        }


def decide_review(
    extraction: Extraction,
    drug_findings: list[DrugNameFinding],
    claims: list[Claim],
) -> ReviewDecision:
    reasons: list[str] = []
    score = 0
    flags = extraction.signal_flags()

    if flags.get("adverse_event"):
        reasons.append("possible adverse event")
        score += 100
    if flags.get("off_label"):
        reasons.append("off-label inquiry")
        score += 80
    if flags.get("escalation"):
        reasons.append("caller requested escalation")
        score += 70
    if any(finding.status != "approved" for finding in drug_findings):
        reasons.append("drug-name verification required")
        score += 60
    if any(not claim.supported for claim in claims):
        reasons.append("unsupported summary claim")
        score += 90
    if extraction.uncertainty and flags.get("medical_info_request"):
        reasons.append("uncertain medical-information request")
        score += 25

    if score >= 90:
        priority, queue = "critical", "safety_review"
    elif score >= 60:
        priority, queue = "high", "compliance_review"
    elif score > 0:
        priority, queue = "medium", "quality_review"
    else:
        priority, queue = "none", None

    return ReviewDecision(
        required=score > 0,
        priority=priority,
        score=score,
        reasons=reasons,
        queue=queue,
    )


class ReviewQueue:
    """In-memory queue ordered by safety score, suitable for demos and tests."""

    def __init__(self) -> None:
        self._items: list[dict[str, Any]] = []

    def enqueue(self, call_id: str, decision: ReviewDecision) -> None:
        if decision.required:
            self._items.append({"call_id": call_id, **decision.to_dict()})
            self._items.sort(key=lambda item: item["score"], reverse=True)

    def items(self) -> list[dict[str, Any]]:
        return list(self._items)

    def __len__(self) -> int:
        return len(self._items)
