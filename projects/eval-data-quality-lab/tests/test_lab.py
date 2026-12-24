import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from lab.benchmark import TASKS, drift_check, run_benchmark
from lab.episode_qa import check_episode, demo_episodes, make_episode, run_qa
from lab.kyb import review_case, run_eval


def test_benchmark_hybrid_is_strong():
    rows, audit = run_benchmark()
    hybrid = next(r for r in rows if r["provider"] == "hybrid")
    assert hybrid["precision_at_1"] >= 0.8
    assert hybrid["precision_at_3"] >= 0.9
    assert len(audit) == 3 * len(TASKS)
    assert all("judge" in r and "latency_ms" in r and "cost_usd" in r for r in audit)


def test_drift_check_detects_change():
    _, audit = run_benchmark()
    changed = [dict(r) for r in audit]
    changed[0]["judge"] = "incorrect" if changed[0]["judge"] == "correct" else "correct"
    assert len(drift_check(audit, changed)) == 1


def test_episode_qa_clean_passes_corrupt_quarantined():
    score, verdict, reasons = check_episode(make_episode(0))
    assert verdict == "PASS" and reasons == []
    for kind in ["timestamp_jump", "nan_joints", "frozen_tactile", "action_spike", "dropped_frames"]:
        score, verdict, reasons = check_episode(make_episode(1, corrupt=kind))
        assert verdict in ("REVIEW", "EXCLUDE"), kind
        assert reasons, kind
    manifest = run_qa(demo_episodes())
    assert manifest["pass"] == 3
    assert manifest["review"] + manifest["exclude"] == 5


def test_kyb_decisions_and_audit():
    assert review_case({"id": "a"})["decision"] == "APPROVE"
    assert review_case({"id": "b", "sanctions_hit": True})["decision"] == "REJECT"
    override = review_case({"id": "c", "registry_mismatch": True, "human_override": "APPROVE"})
    assert override["decision"] == "REVIEW"
    assert override["final_decision"] == "APPROVE"
    assert override["evidence"]
    result = run_eval()
    assert result["accuracy"] == 1.0
    assert result["false_approve_rate"] == 0.0


def test_finance_ops():
    from lab.finance_ops import collections_outcome, run_eval as finance_eval
    result = finance_eval()
    assert result["accuracy"] == 1.0
    assert result["false_approve_rate"] == 0.0
    assert collections_outcome("we will pay by Friday")["outcome"] == "PROMISE_TO_PAY"
    assert collections_outcome("this invoice is wrong")["outcome"] == "DISPUTE_LOGGED"
