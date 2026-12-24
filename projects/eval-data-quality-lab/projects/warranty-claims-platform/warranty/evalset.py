"""Deterministic 40-case labelled evaluation set."""

from __future__ import annotations

from datetime import date, timedelta

PURCHASE = date(2025, 1, 10)


def _claim(claim_id: str, **overrides) -> dict:
    base = {
        "claim_id": claim_id,
        "policy_id": "POL-EVAL",
        "product": "Laptop",
        "category": "electronics",
        "region": "north",
        "peril": "accidental damage",
        "amount": 420,
        "product_price": 1100,
        "purchase_date": PURCHASE.isoformat(),
        "incident_date": (PURCHASE + timedelta(days=120)).isoformat(),
        "filed_at": (PURCHASE + timedelta(days=122)).isoformat() + "T10:00:00",
        "evidence": ["invoice", "damage_photo"],
        "claimant_id": f"customer-{claim_id}",
        "prior_claims": 0,
        "invoice_verified": True,
        "description": "Dropped the laptop and the corner cracked.",
    }
    base.update(overrides)
    return base


def labelled_cases() -> list[tuple[dict, str]]:
    cases: list[tuple[dict, str]] = []

    clean_perils = ["accidental damage", "mechanical failure", "electrical failure",
                    "screen crack", "shipping damage"]
    for i in range(10):
        cases.append((_claim(f"clean-{i}", peril=clean_perils[i % len(clean_perils)],
                             amount=180 + 40 * i), "AUTO_APPROVE"))

    for i, peril in enumerate(["cosmetic damage", "intentional damage", "theft", "loss",
                               "cosmetic damage"]):
        cases.append((_claim(f"excluded-{i}", peril=peril), "DENY"))

    for i in range(5):
        incident = PURCHASE + timedelta(days=800 + 30 * i)
        cases.append((_claim(f"expired-{i}", incident_date=incident.isoformat(),
                             filed_at=incident.isoformat() + "T09:00:00"), "DENY"))

    for i in range(5):
        evidence = [] if i % 2 else ["invoice"]
        cases.append((_claim(f"evidence-{i}", evidence=evidence), "REQUEST_EVIDENCE"))

    for i in range(5):
        cases.append((_claim(f"fraud-{i}", duplicate_of=f"clean-{i}",
                             prior_claims=3, invoice_verified=False), "HUMAN_REVIEW"))

    for i in range(5):
        if i < 3:
            cases.append((_claim(f"unknown-policy-{i}", policy_id="POL-MISSING"),
                          "HUMAN_REVIEW"))
        else:
            cases.append((_claim(f"unknown-peril-{i}", peril="water damage"),
                          "HUMAN_REVIEW"))

    for i in range(5):
        cases.append((_claim(f"over-cap-{i}", amount=1800 + 100 * i,
                             product_price=2400), "HUMAN_REVIEW"))

    assert len(cases) == 40, len(cases)
    return cases
