from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .extraction import Extraction
from .models import Span, Transcript

CLAIM_TEMPLATES = {
    "adverse_event": "A possible adverse event was mentioned and requires safety review.",
    "off_label": "An off-label use question was raised and requires compliant handling.",
    "medical_info_request": "Medical information was requested.",
    "escalation": "The caller requested escalation or human assistance.",
    "follow_up_required": "A follow-up action was requested.",
    "prior_authorization": "Coverage or prior-authorization support was discussed.",
    "enrollment": "Enrollment or therapy-start support was discussed.",
    "adherence": "Medication adherence or refill behaviour was discussed.",
}


@dataclass
class Claim:
    claim_id: str
    text: str
    citations: list[Span]
    supported: bool
    support_reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "text": self.text,
            "supported": self.supported,
            "support_reason": self.support_reason,
            "citations": [span.to_dict() for span in self.citations],
        }


def validate_citation(transcript: Transcript, span: Span) -> bool:
    return (
        0 <= span.start < span.end <= len(transcript.text)
        and transcript.text[span.start : span.end] == span.text
        and bool(span.text.strip())
    )


def build_grounded_claims(transcript: Transcript, extraction: Extraction) -> list[Claim]:
    claims: list[Claim] = []
    for signal_name, template in CLAIM_TEMPLATES.items():
        signal = extraction.signals[signal_name]
        if not signal.present:
            continue
        valid = [span for span in signal.evidence if validate_citation(transcript, span)]
        claims.append(
            Claim(
                claim_id=f"claim-{signal_name}",
                text=template,
                citations=valid,
                supported=bool(valid),
                support_reason="exact transcript span citation" if valid else "missing valid citation",
            )
        )
    return claims


def check_claims(transcript: Transcript, claims: list[Claim]) -> dict[str, Any]:
    checked: list[Claim] = []
    for claim in claims:
        valid = [span for span in claim.citations if validate_citation(transcript, span)]
        checked.append(
            Claim(
                claim_id=claim.claim_id,
                text=claim.text,
                citations=valid,
                supported=bool(valid),
                support_reason="exact transcript span citation" if valid else "missing valid citation",
            )
        )
    unsupported = [claim for claim in checked if not claim.supported]
    return {
        "claims": checked,
        "total_claims": len(checked),
        "unsupported_claims": len(unsupported),
        "unsupported_claim_rate": round(len(unsupported) / len(checked), 4) if checked else 0.0,
        "crm_write_allowed": not unsupported,
    }
