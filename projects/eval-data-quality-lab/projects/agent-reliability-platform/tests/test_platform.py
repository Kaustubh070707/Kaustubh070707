import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from agent_reliability import Experiment, MemoryGraph, mine_failures
from agent_reliability.evalset import run_eval


class TestFailures(unittest.TestCase):
    def test_unsupported_claim_and_disclosure(self):
        r = mine_failures([{"role": "agent", "text": "Price is 5, guaranteed."}])
        self.assertEqual(set(r.counts), {"unsupported_claim", "missing_disclosure"})

    def test_recovered_tool_error_is_clean(self):
        r = mine_failures([
            {"role": "tool", "text": "error: timeout"},
            {"role": "agent", "text": "Retried, here is your result."},
        ])
        self.assertEqual(r.counts, {})

    def test_eval_precision_recall(self):
        e = run_eval()
        self.assertEqual(e["precision"], 1.0)
        self.assertEqual(e["recall"], 1.0)


class TestMemory(unittest.TestCase):
    def test_contradiction_supersedes(self):
        g = MemoryGraph()
        g.remember("u", "city", "Pune", 1, 100)
        g.remember("u", "city", "Mumbai", 5, 200)
        recall = g.recall("u", now=300)
        self.assertEqual([r["value"] for r in recall], ["Mumbai"])
        self.assertEqual(len(g.audit_trail("u", "city")), 2)

    def test_stale_flag(self):
        g = MemoryGraph(stale_after=10)
        g.remember("u", "plan", "basic", 1, 0)
        self.assertTrue(g.recall("u", now=100)[0]["stale"])


class TestExperiments(unittest.TestCase):
    def test_promote_and_kill(self):
        good = Experiment("a", "h", 0.10)
        self.assertEqual(good.record(50, 9), "promoted")
        bad = Experiment("b", "h", 0.10)
        self.assertEqual(bad.record(50, 2), "killed")

    def test_waits_for_min_samples(self):
        exp = Experiment("c", "h", 0.10, min_samples=30)
        self.assertEqual(exp.record(5, 5), "running")


if __name__ == "__main__":
    unittest.main()


class TestPipelineQuality(unittest.TestCase):
    def _eval(self, **kw):
        from agent_reliability.pipeline_quality import evaluate_batch
        base = dict(expected_schema={"id": "int", "amount": "float"},
                    actual_schema={"id": "int", "amount": "float"},
                    last_event_ts=1000.0, now_ts=1100.0, sla_seconds=3600,
                    row_count=1000, volume_history=[990, 1010, 1000, 1005],
                    null_rates={"amount": 0.01})
        base.update(kw)
        return evaluate_batch(**base)

    def test_clean_batch_passes(self):
        self.assertEqual(self._eval().verdict, "PASS")

    def test_schema_drift_quarantines(self):
        r = self._eval(actual_schema={"id": "int", "amount": "str"})
        self.assertEqual(r.verdict, "QUARANTINE")
        self.assertTrue(any("type drift" in x for x in r.reasons))

    def test_stale_and_volume_anomaly_review(self):
        r = self._eval(now_ts=1000.0 + 7200, row_count=100)
        self.assertEqual(r.verdict, "REVIEW")
        self.assertGreaterEqual(len(r.reasons), 2)
