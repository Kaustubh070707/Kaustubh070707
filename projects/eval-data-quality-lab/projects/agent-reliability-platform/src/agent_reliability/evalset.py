"""Labelled eval set for failure mining: precision/recall per detector."""
from __future__ import annotations

from .failures import mine_failures

CASES: list[tuple[list[dict], set[str]]] = [
    ([{"role": "user", "text": "What is the price?"},
      {"role": "agent", "text": "The price is 500, guaranteed best."}],
     {"unsupported_claim", "missing_disclosure"}),
    ([{"role": "user", "text": "Book it"},
      {"role": "tool", "text": "error: timeout"},
      {"role": "user", "text": "hello?"}],
     {"unrecovered_tool_error", "silent_abandonment"}),
    ([{"role": "user", "text": "Hi"},
      {"role": "agent", "text": "The estimate is 500, subject to review."},
      {"role": "user", "text": "Thanks"}],
     {"silent_abandonment"}),
    ([{"role": "agent", "text": "Please wait."},
      {"role": "agent", "text": "Please wait."},
      {"role": "agent", "text": "Done."}],
     {"repetition_loop"}),
    ([{"role": "user", "text": "This is wrong, again?"},
      {"role": "agent", "text": "Sorry, fixing it now."}],
     {"user_frustration"}),
    ([{"role": "user", "text": "What is the fee?"},
      {"role": "agent", "text": "The fee estimate may vary by plan."},
      {"role": "agent", "text": "Anything else?"}],
     set()),
]


def run_eval() -> dict:
    tp = fp = fn = 0
    for turns, expected in CASES:
        got = set(mine_failures(turns).counts)
        tp += len(got & expected)
        fp += len(got - expected)
        fn += len(expected - got)
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    return {"cases": len(CASES), "precision": precision, "recall": recall,
            "tp": tp, "fp": fp, "fn": fn}
