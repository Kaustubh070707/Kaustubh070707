import sys
import unittest
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from warranty.claims import ingest_claim, normalise_peril
from warranty.decision import decide
from warranty.evalset import labelled_cases
from warranty.fraud import score_fraud
from warranty.platform import DEFAULT_POLICY_TEXT, WarrantyPlatform, quote
from warranty.policy import parse_policy
from warranty.retrieval import ClauseIndex
from warranty.routing import route_vendor


def make_platform():
    platform = WarrantyPlatform()
    platform.issue_policy("POL-1", 1100, "electronics", date(2025, 1, 10))
    return platform


def raw_claim(**overrides):
    base = {
        "claim_id": "c1", "policy_id": "POL-1", "peril": "accidental damage",
        "amount": 420, "product_price": 1100, "purchase_date": "2025-01-10",
        "incident_date": "2025-06-01", "filed_at": "2025-06-02T10:00:00",
        "evidence": ["invoice", "damage_photo"], "category": "electronics",
        "region": "north", "description": "Dropped it.",
    }
    base.update(overrides)
    return base


class PolicyParsingTests(unittest.TestCase):
    def test_parses_rules(self):
        rules = parse_policy("POL-1", DEFAULT_POLICY_TEXT)
        self.assertIn("accidental damage", rules.covered_perils)
        self.assertIn("cosmetic damage", rules.excluded_perils)
        self.assertEqual(rules.deductible, 25)
        self.assertEqual(rules.payout_cap, 1500)
        self.assertEqual(rules.claim_window_days, 730)
        self.assertEqual(set(rules.required_evidence), {"invoice", "damage_photo"})
        self.assertEqual(rules.parse_warnings, [])

    def test_exclusion_wins_over_coverage(self):
        rules = parse_policy("P", "This plan covers theft. This plan excludes theft.")
        self.assertIn("theft", rules.excluded_perils)
        self.assertNotIn("theft", rules.covered_perils)

    def test_unparseable_policy_warns(self):
        rules = parse_policy("P", "Some marketing copy with no terms.")
        self.assertTrue(rules.parse_warnings)


class RetrievalTests(unittest.TestCase):
    def test_hybrid_retrieval_finds_exclusion_clause(self):
        rules = parse_policy("POL-1", DEFAULT_POLICY_TEXT)
        results = ClauseIndex(rules.clauses).search("cosmetic damage excluded", top_k=2)
        self.assertTrue(any("cosmetic" in r["text"].lower() for r in results))
        self.assertTrue(all("bm25" in r and "tfidf" in r for r in results))


class ClaimIngestionTests(unittest.TestCase):
    def test_normalises_peril_aliases(self):
        self.assertEqual(normalise_peril("cracked screen"), "screen crack")
        self.assertEqual(normalise_peril("stolen"), "theft")

    def test_validation_errors_recorded(self):
        claim = ingest_claim({"claim_id": "x"})
        self.assertTrue(claim.validation_errors)


class DecisionTests(unittest.TestCase):
    def test_clean_claim_auto_approves_with_citation_and_vendor(self):
        decision = make_platform().submit_claim(raw_claim())
        self.assertEqual(decision["route"], "AUTO_APPROVE")
        self.assertEqual(decision["payout"], 395)  # 420 - 25 deductible
        self.assertTrue(decision["citations"])
        self.assertIsNotNone(decision["vendor"]["vendor_id"])
        self.assertIsNotNone(decision["vendor"]["sla_due_at"])

    def test_excluded_peril_denied_with_citation(self):
        decision = make_platform().submit_claim(raw_claim(peril="cosmetic damage"))
        self.assertEqual(decision["route"], "DENY")
        self.assertIn("cosmetic", decision["citations"][0]["text"].lower())

    def test_unknown_coverage_pauses(self):
        decision = make_platform().submit_claim(raw_claim(peril="water damage"))
        self.assertEqual(decision["route"], "HUMAN_REVIEW")
        self.assertTrue(decision["paused"])
        self.assertIn("cannot be confirmed", decision["reasons"][0])

    def test_missing_policy_pauses(self):
        decision = make_platform().submit_claim(raw_claim(policy_id="NOPE"))
        self.assertEqual(decision["route"], "HUMAN_REVIEW")

    def test_missing_evidence_requests_evidence(self):
        decision = make_platform().submit_claim(raw_claim(evidence=["invoice"]))
        self.assertEqual(decision["route"], "REQUEST_EVIDENCE")

    def test_expired_claim_denied(self):
        decision = make_platform().submit_claim(
            raw_claim(incident_date="2027-06-01", filed_at="2027-06-02T10:00:00"))
        self.assertEqual(decision["route"], "DENY")

    def test_over_cap_needs_human_signoff(self):
        decision = make_platform().submit_claim(raw_claim(amount=2000, product_price=3000))
        self.assertEqual(decision["route"], "HUMAN_REVIEW")

    def test_high_fraud_pauses_not_denies(self):
        decision = make_platform().submit_claim(
            raw_claim(duplicate_of="c0", prior_claims=3, invoice_verified=False))
        self.assertEqual(decision["route"], "HUMAN_REVIEW")
        self.assertEqual(decision["fraud"]["band"], "high")


class FraudTests(unittest.TestCase):
    def test_signals_accumulate(self):
        claim = ingest_claim(raw_claim(duplicate_of="c0", prior_claims=3,
                                       invoice_verified=False, amount=2000))
        result = score_fraud(claim)
        self.assertGreaterEqual(result["score"], 60)
        names = {s["signal"] for s in result["signals"]}
        self.assertIn("duplicate_claim", names)
        self.assertIn("amount_exceeds_price", names)


class RoutingTests(unittest.TestCase):
    def test_vendor_meets_sla_and_capacity(self):
        routed = route_vendor("electronics", "north", datetime(2025, 6, 2, 10))
        self.assertIsNotNone(routed["vendor_id"])
        self.assertTrue(routed["meets_target_sla"])
        self.assertIsNotNone(routed["sla_due_at"])

    def test_no_capacity_returns_none(self):
        routed = route_vendor("electronics", "north", datetime(2025, 6, 2),
                              open_assignments={"vendor-north-electronics": 99,
                                                "vendor-south-electronics": 99,
                                                "vendor-express": 99})
        self.assertIsNone(routed["vendor_id"])


class PlatformTests(unittest.TestCase):
    def test_quote_pricing(self):
        priced = quote(1000, "electronics", term_days=365)
        self.assertEqual(priced["premium"], 90.0)
        loaded = quote(1000, "electronics", term_days=365,
                       risk_factors=["commercial_use"])
        self.assertGreater(loaded["premium"], priced["premium"])

    def test_eval_set_metrics(self):
        platform = WarrantyPlatform()
        platform.issue_policy("POL-EVAL", 1100, "electronics", date(2025, 1, 10))
        platform.premiums_collected = 198.0 * 40
        labels = {}
        for raw, expected in labelled_cases():
            labels[raw["claim_id"]] = expected
            platform.submit_claim(raw)
        metrics = platform.metrics(labels)
        self.assertEqual(metrics["claims"], 40)
        self.assertEqual(metrics["routing_accuracy"], 1.0)
        self.assertEqual(metrics["false_approve_rate"], 0.0)
        self.assertEqual(metrics["routes"]["AUTO_APPROVE"], 10)
        self.assertIsNotNone(metrics["loss_ratio_proxy"])
        self.assertGreater(metrics["cost_per_claim"], 0)


if __name__ == "__main__":
    unittest.main()
