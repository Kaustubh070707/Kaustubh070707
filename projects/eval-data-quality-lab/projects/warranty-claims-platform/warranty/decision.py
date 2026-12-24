"""Deterministic eligibility decisioning with cited clauses.

Retrieval supplies supporting clause text; rules decide. When coverage
cannot be confirmed from the policy on record, the claim pauses for human
review rather than being guessed into an approval or a denial.
"""

from __future__ import annotations

from .claims import Claim
from .fraud import score_fraud
from .policy import PolicyRules
from .retrieval import ClauseIndex
from .routing import route_vendor

ROUTES = ("AUTO_APPROVE", "REQUEST_EVIDENCE", "HUMAN_REVIEW", "DENY")

# Simulated handling cost and minutes per route, for operations metrics.
ROUTE_COST = {"AUTO_APPROVE": 0.40, "REQUEST_EVIDENCE": 2.00, "HUMAN_REVIEW": 12.00, "DENY": 1.00}
ROUTE_MINUTES = {"AUTO_APPROVE": 1.0, "REQUEST_EVIDENCE": 30.0, "HUMAN_REVIEW": 240.0, "DENY": 15.0}


def decide(claim: Claim, rules: PolicyRules | None, open_assignments: dict | None = None) -> dict:
    fraud = score_fraud(claim)
    base = {
        "claim_id": claim.claim_id,
        "policy_id": claim.policy_id,
        "peril": claim.peril,
        "amount": claim.amount,
        "fraud": fraud,
        "citations": [],
        "reasons": [],
        "payout": 0.0,
        "vendor": None,
    }

    def finish(route: str, reasons: list[str], citations: list[dict] | None = None,
               payout: float = 0.0) -> dict:
        result = dict(base)
        result.update({
            "route": route,
            "reasons": reasons,
            "citations": citations or [],
            "payout": round(payout, 2),
            "handling_cost": ROUTE_COST[route],
            "decision_minutes": ROUTE_MINUTES[route],
            "paused": route == "HUMAN_REVIEW",
        })
        if route == "AUTO_APPROVE":
            result["vendor"] = route_vendor(
                claim.category, claim.region, claim.filed_at,
                open_assignments=open_assignments,
            )
        return result

    if claim.validation_errors:
        return finish("HUMAN_REVIEW",
                      ["claim payload failed validation; coverage cannot be confirmed"]
                      + claim.validation_errors)

    if rules is None:
        return finish("HUMAN_REVIEW",
                      ["no policy on record; coverage cannot be confirmed, pausing for review"])

    index = ClauseIndex(rules.clauses)
    retrieved = index.search(f"{claim.peril} coverage exclusion evidence", top_k=3)

    if claim.peril in rules.excluded_perils:
        clause = rules.clause_for(claim.peril, "exclusion")
        citations = [{"clause_id": clause.clause_id, "text": clause.text}] if clause else retrieved[:1]
        return finish("DENY", [f"{claim.peril} is an excluded peril under the policy"], citations)

    if claim.peril not in rules.covered_perils:
        return finish(
            "HUMAN_REVIEW",
            [f"{claim.peril} is not listed as covered or excluded; "
             "coverage cannot be confirmed, pausing for review"],
            retrieved[:2],
        )

    coverage_clause = rules.clause_for(claim.peril, "coverage")
    citations = ([{"clause_id": coverage_clause.clause_id, "text": coverage_clause.text}]
                 if coverage_clause else retrieved[:1])

    if (
        rules.claim_window_days is not None
        and claim.purchase_date and claim.incident_date
        and (claim.incident_date - claim.purchase_date).days > rules.claim_window_days
    ):
        return finish(
            "DENY",
            [f"incident is outside the {rules.claim_window_days}-day claim window"],
            citations,
        )

    if claim.purchase_date and claim.incident_date and claim.incident_date < claim.purchase_date:
        return finish("HUMAN_REVIEW",
                      ["incident predates purchase; timeline cannot be confirmed"], citations)

    missing = [e for e in rules.required_evidence if e not in claim.evidence]
    if missing:
        return finish("REQUEST_EVIDENCE",
                      [f"required evidence missing: {', '.join(missing)}"], citations)

    if fraud["band"] == "high":
        return finish(
            "HUMAN_REVIEW",
            [f"fraud/abuse score {fraud['score']} ({fraud['band']}); "
             "pausing for review instead of auto-deciding"],
            citations,
        )
    if fraud["band"] == "medium":
        return finish(
            "REQUEST_EVIDENCE",
            [f"fraud/abuse score {fraud['score']} ({fraud['band']}); "
             "additional evidence required before decision"],
            citations,
        )

    if rules.payout_cap is not None and claim.amount > rules.payout_cap:
        return finish(
            "HUMAN_REVIEW",
            [f"amount {claim.amount:.0f} exceeds payout cap {rules.payout_cap:.0f}; "
             "partial-payout decision needs human sign-off"],
            citations,
        )

    payout = max(0.0, claim.amount - rules.deductible)
    if rules.payout_cap is not None:
        payout = min(payout, rules.payout_cap)
    return finish(
        "AUTO_APPROVE",
        [f"{claim.peril} is covered, evidence complete, fraud score {fraud['score']} (low)"],
        citations,
        payout=payout,
    )
