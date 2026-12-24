import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from platform import collections_outcome, reconcile, review_expense, run_platform


def test_platform_report():
    report = run_platform()
    assert report["ap_eval"]["accuracy"] == 1.0
    assert report["ap_eval"]["false_approve_rate"] == 0.0
    assert report["automation_candidates"][0]["recommendation"] == "automate first"
    assert report["reconciliation"]["auto_match_rate"] > 0.8


def test_reconcile_unmatched_reasons():
    result = reconcile([{"amount": 10, "reference": "A"}],
                       [{"amount": 10, "reference": "A"}, {"amount": 5, "reference": "B"}])
    assert result["matched"] == ["A"]
    assert result["unmatched_ledger"][0]["reference"] == "B"


def test_expense_and_collections():
    assert review_expense({"id": "e", "amount": 10, "receipt": True,
                           "policy_limit": 100, "category": "travel"})["decision"] == "APPROVE"
    assert collections_outcome("we will pay tomorrow", {})["outcome"] == "PROMISE_TO_PAY"
    assert collections_outcome("this is wrong, never received", {})["outcome"] == "DISPUTE_LOGGED"
