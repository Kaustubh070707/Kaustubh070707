from __future__ import annotations

import time
from typing import Any

from .crm import build_crm_record
from .drug_names import DEFAULT_APPROVED_DRUGS, check_drug_names
from .extraction import extract_signals
from .grounding import build_grounded_claims, check_claims
from .ingestion import transcript_from_record
from .models import Transcript
from .review import ReviewQueue, decide_review

# Illustrative local-processing estimate; replace with provider pricing if an
# external model is added behind the same interfaces.
ESTIMATED_COST_PER_1K_TOKENS_USD = 0.002


class CallSignalPipeline:
    def __init__(self, approved_drugs: tuple[str, ...] = DEFAULT_APPROVED_DRUGS) -> None:
        self.approved_drugs = approved_drugs
        self.review_queue = ReviewQueue()

    def process(self, transcript: Transcript) -> dict[str, Any]:
        started = time.perf_counter()
        extraction = extract_signals(transcript)
        drug_findings = check_drug_names(transcript, self.approved_drugs)
        claims = build_grounded_claims(transcript, extraction)
        grounding = check_claims(transcript, claims)
        checked_claims = grounding["claims"]
        review = decide_review(extraction, drug_findings, checked_claims)
        self.review_queue.enqueue(transcript.call_id, review)
        crm_record = build_crm_record(
            transcript, extraction, checked_claims, drug_findings, review
        )
        latency_ms = (time.perf_counter() - started) * 1000
        token_estimate = max(1, len(transcript.text.split()))

        return {
            "call_id": transcript.call_id,
            "transcript": transcript.to_dict(),
            "extraction": extraction.to_dict(),
            "drug_name_findings": [finding.to_dict() for finding in drug_findings],
            "grounding": {
                "total_claims": grounding["total_claims"],
                "unsupported_claims": grounding["unsupported_claims"],
                "unsupported_claim_rate": grounding["unsupported_claim_rate"],
                "crm_write_allowed": grounding["crm_write_allowed"],
                "claims": [claim.to_dict() for claim in checked_claims],
            },
            "review": review.to_dict(),
            "crm_record": crm_record,
            "latency_ms": round(latency_ms, 3),
            "estimated_cost_usd": round(
                token_estimate / 1000 * ESTIMATED_COST_PER_1K_TOKENS_USD, 6
            ),
        }

    def process_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return self.process(transcript_from_record(record))

    def process_many(self, transcripts: list[Transcript]) -> list[dict[str, Any]]:
        return [self.process(transcript) for transcript in transcripts]
