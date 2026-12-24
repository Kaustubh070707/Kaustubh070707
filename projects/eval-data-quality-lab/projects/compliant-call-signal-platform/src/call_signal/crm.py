from __future__ import annotations

from typing import Any

from .drug_names import DrugNameFinding
from .extraction import Extraction
from .grounding import Claim
from .models import Transcript
from .review import ReviewDecision


def build_crm_record(
    transcript: Transcript,
    extraction: Extraction,
    claims: list[Claim],
    drug_findings: list[DrugNameFinding],
    review: ReviewDecision,
) -> dict[str, Any]:
    flags = extraction.signal_flags()
    unsupported = [claim for claim in claims if not claim.supported]
    write_status = "blocked_for_review" if review.required or unsupported else "ready_to_write"

    return {
        "call_id": transcript.call_id,
        "write_status": write_status,
        "intent": extraction.intent,
        "summary_claims": [claim.to_dict() for claim in claims],
        "signals": flags,
        "follow_ups": extraction.follow_ups,
        "sentiment": extraction.sentiment,
        "uncertainty": extraction.uncertainty,
        "drug_name_findings": [finding.to_dict() for finding in drug_findings],
        "review": review.to_dict(),
        "source_metadata": transcript.metadata,
    }
