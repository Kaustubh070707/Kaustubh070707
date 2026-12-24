"""Fraud and abuse signal scoring. Signals route claims; they never deny alone."""

from __future__ import annotations

from .claims import Claim


def score_fraud(claim: Claim) -> dict:
    signals: list[dict] = []

    def add(name: str, points: int, detail: str) -> None:
        signals.append({"signal": name, "points": points, "detail": detail})

    if claim.duplicate_of:
        add("duplicate_claim", 45, f"matches earlier claim {claim.duplicate_of}")
    if claim.prior_claims >= 3:
        add("repeat_claimant", 25, f"{claim.prior_claims} prior claims on record")
    elif claim.prior_claims == 2:
        add("repeat_claimant", 12, "2 prior claims on record")
    if (
        claim.purchase_date and claim.incident_date
        and claim.incident_date < claim.purchase_date
    ):
        add("impossible_timeline", 50, "incident date is before purchase date")
    if claim.filed_at and claim.incident_date and claim.filed_at.date() < claim.incident_date:
        add("impossible_timeline", 50, "claim filed before the incident date")
    if claim.product_price and claim.amount > claim.product_price:
        add("amount_exceeds_price", 30,
            f"claim amount {claim.amount:.0f} exceeds product price {claim.product_price:.0f}")
    if not claim.invoice_verified:
        add("invoice_unverified", 20, "purchase invoice could not be verified")
    if (
        claim.purchase_date and claim.incident_date
        and 0 <= (claim.incident_date - claim.purchase_date).days < 7
        and claim.amount >= 300
    ):
        add("early_high_value_claim", 15, "high-value claim within 7 days of purchase")
    description = claim.description.lower()
    if claim.peril == "theft" and "lost" in description:
        add("description_mismatch", 15, "theft claim describes the item as lost")
    if claim.peril == "accidental damage" and "stopped working" in description:
        add("description_mismatch", 10, "accidental-damage claim describes a breakdown")

    score = min(100, sum(s["points"] for s in signals))
    band = "high" if score >= 60 else "medium" if score >= 30 else "low"
    return {"score": score, "band": band, "signals": signals}
