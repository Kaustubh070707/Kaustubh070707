"""End-to-end platform: quoting, policy issuance, claims and metrics."""

from __future__ import annotations

import statistics
from collections import Counter
from datetime import date, timedelta

from .claims import ingest_claim
from .decision import decide
from .policy import PolicyRules, parse_policy

CATEGORY_BASE_RATE = {
    "electronics": 0.09,
    "appliance": 0.07,
    "furniture": 0.05,
    "fitness": 0.06,
}
DEFAULT_POLICY_TEXT = (
    "This plan covers accidental damage, mechanical failure, electrical failure, "
    "screen crack and shipping damage. "
    "This plan excludes cosmetic damage, intentional damage, theft and loss. "
    "A deductible of $25 applies to every approved claim. "
    "The payout cap is $1500 per claim. "
    "The claim window is 730 days from purchase. "
    "Claims must provide evidence: invoice and damage photo."
)


def quote(product_price: float, category: str, term_days: int = 730,
          risk_factors: list[str] | None = None) -> dict:
    """Real-time checkout quote from price, category, term and risk signals."""
    base_rate = CATEGORY_BASE_RATE.get(category.lower(), 0.08)
    term_factor = term_days / 365
    risk_loading = 1.0
    notes = []
    for factor in risk_factors or []:
        if factor == "high_claim_history":
            risk_loading *= 1.25
            notes.append("high claim history loading +25%")
        elif factor == "commercial_use":
            risk_loading *= 1.40
            notes.append("commercial use loading +40%")
        elif factor == "low_risk_customer":
            risk_loading *= 0.90
            notes.append("low-risk customer discount -10%")
    premium = round(product_price * base_rate * term_factor * risk_loading, 2)
    return {
        "product_price": product_price,
        "category": category.lower(),
        "term_days": term_days,
        "base_rate": base_rate,
        "risk_loading": round(risk_loading, 3),
        "premium": premium,
        "premium_pct_of_price": round(100 * premium / product_price, 2) if product_price else None,
        "notes": notes,
    }


class WarrantyPlatform:
    def __init__(self) -> None:
        self.policies: dict[str, PolicyRules] = {}
        self.policy_meta: dict[str, dict] = {}
        self.decisions: list[dict] = []
        self.open_assignments: Counter = Counter()
        self.premiums_collected = 0.0

    def register_policy(self, policy_id: str, policy_text: str,
                        premium: float = 0.0, purchase_date: date | None = None) -> dict:
        rules = parse_policy(policy_id, policy_text)
        self.policies[policy_id] = rules
        self.premiums_collected += premium
        meta = {
            "policy_id": policy_id,
            "status": "active",
            "premium": premium,
            "purchase_date": purchase_date.isoformat() if purchase_date else None,
            "covered_perils": rules.covered_perils,
            "excluded_perils": rules.excluded_perils,
            "deductible": rules.deductible,
            "payout_cap": rules.payout_cap,
            "claim_window_days": rules.claim_window_days,
            "required_evidence": rules.required_evidence,
            "parse_warnings": rules.parse_warnings,
        }
        self.policy_meta[policy_id] = meta
        return meta

    def issue_policy(self, policy_id: str, product_price: float, category: str,
                     purchase_date: date, term_days: int = 730,
                     policy_text: str = DEFAULT_POLICY_TEXT,
                     risk_factors: list[str] | None = None) -> dict:
        priced = quote(product_price, category, term_days, risk_factors)
        meta = self.register_policy(policy_id, policy_text,
                                    premium=priced["premium"], purchase_date=purchase_date)
        meta["quote"] = priced
        meta["coverage_end"] = (purchase_date + timedelta(days=term_days)).isoformat()
        return meta

    def submit_claim(self, raw: dict) -> dict:
        claim = ingest_claim(raw)
        decision = decide(claim, self.policies.get(claim.policy_id),
                          open_assignments=dict(self.open_assignments))
        if decision.get("vendor") and decision["vendor"].get("vendor_id"):
            self.open_assignments[decision["vendor"]["vendor_id"]] += 1
        self.decisions.append(decision)
        return decision

    def metrics(self, labels: dict[str, str] | None = None) -> dict:
        decisions = self.decisions
        total = len(decisions)
        if not total:
            return {"claims": 0}
        routes = Counter(d["route"] for d in decisions)
        payouts = sum(d["payout"] for d in decisions)
        handling = sum(d["handling_cost"] for d in decisions)
        result = {
            "claims": total,
            "routes": dict(routes),
            "auto_approval_rate": round(routes.get("AUTO_APPROVE", 0) / total, 3),
            "human_review_rate": round(routes.get("HUMAN_REVIEW", 0) / total, 3),
            "median_time_to_decision_minutes": statistics.median(
                d["decision_minutes"] for d in decisions),
            "cost_per_claim": round(handling / total, 2),
            "total_payouts": round(payouts, 2),
            "premiums_collected": round(self.premiums_collected, 2),
            "loss_ratio_proxy": (round(payouts / self.premiums_collected, 3)
                                 if self.premiums_collected else None),
            "vendor_assignments": dict(self.open_assignments),
        }
        if labels:
            labelled = [d for d in decisions if d["claim_id"] in labels]
            correct = sum(d["route"] == labels[d["claim_id"]] for d in labelled)
            false_approve = sum(
                d["route"] == "AUTO_APPROVE" and labels[d["claim_id"]] != "AUTO_APPROVE"
                for d in labelled
            )
            result.update({
                "labelled_cases": len(labelled),
                "routing_accuracy": round(correct / len(labelled), 3) if labelled else None,
                "false_approve_rate": round(false_approve / len(labelled), 3) if labelled else None,
                "false_approvals": false_approve,
            })
        return result
