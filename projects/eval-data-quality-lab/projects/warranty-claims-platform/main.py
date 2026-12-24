"""CLI demo: quote, issue a policy, adjudicate sample claims, run the eval."""

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from warranty.evalset import labelled_cases
from warranty.platform import WarrantyPlatform, quote


def main() -> None:
    print("== Checkout quote ==")
    print(json.dumps(quote(1100, "electronics", term_days=730), indent=2))

    platform = WarrantyPlatform()
    print("\n== Policy issuance ==")
    issued = platform.issue_policy("POL-DEMO", 1100, "electronics", date(2025, 1, 10))
    print(json.dumps({k: issued[k] for k in
                      ("policy_id", "status", "covered_perils", "excluded_perils",
                       "deductible", "payout_cap", "claim_window_days",
                       "required_evidence", "coverage_end")}, indent=2))

    samples = [
        {"claim_id": "demo-clean", "policy_id": "POL-DEMO", "peril": "screen crack",
         "amount": 320, "product_price": 1100, "purchase_date": "2025-01-10",
         "incident_date": "2025-06-01", "filed_at": "2025-06-02T10:00:00",
         "evidence": ["invoice", "damage_photo"], "category": "electronics",
         "region": "north", "description": "Screen cracked after a drop."},
        {"claim_id": "demo-excluded", "policy_id": "POL-DEMO", "peril": "cosmetic damage",
         "amount": 150, "product_price": 1100, "purchase_date": "2025-01-10",
         "incident_date": "2025-06-01", "filed_at": "2025-06-02T10:00:00",
         "evidence": ["invoice", "damage_photo"], "description": "Scratches on the lid."},
        {"claim_id": "demo-unknown", "policy_id": "POL-DEMO", "peril": "water damage",
         "amount": 500, "product_price": 1100, "purchase_date": "2025-01-10",
         "incident_date": "2025-06-01", "filed_at": "2025-06-02T10:00:00",
         "evidence": ["invoice", "damage_photo"], "description": "Liquid spill."},
        {"claim_id": "demo-fraud", "policy_id": "POL-DEMO", "peril": "accidental damage",
         "amount": 900, "product_price": 1100, "purchase_date": "2025-01-10",
         "incident_date": "2025-06-01", "filed_at": "2025-06-02T10:00:00",
         "evidence": ["invoice", "damage_photo"], "duplicate_of": "demo-clean",
         "prior_claims": 3, "invoice_verified": False,
         "description": "Dropped again."},
    ]
    print("\n== Sample claim decisions ==")
    for raw in samples:
        decision = platform.submit_claim(raw)
        print(f"{decision['claim_id']}: {decision['route']} "
              f"payout={decision['payout']} fraud={decision['fraud']['score']} "
              f"reasons={decision['reasons']} citations="
              f"{[c['clause_id'] for c in decision['citations']]} "
              f"vendor={(decision['vendor'] or {}).get('vendor_id')}")

    print("\n== 40-case labelled eval ==")
    eval_platform = WarrantyPlatform()
    eval_platform.issue_policy("POL-EVAL", 1100, "electronics", date(2025, 1, 10))
    # Premium base for the loss-ratio proxy: one premium per evaluated policy.
    eval_platform.premiums_collected = 198.0 * 40
    labels = {}
    for raw, expected in labelled_cases():
        labels[raw["claim_id"]] = expected
        eval_platform.submit_claim(raw)
    print(json.dumps(eval_platform.metrics(labels), indent=2))


if __name__ == "__main__":
    main()
