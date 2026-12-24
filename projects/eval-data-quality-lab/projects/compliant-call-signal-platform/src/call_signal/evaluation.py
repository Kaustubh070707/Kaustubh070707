from __future__ import annotations

import statistics
from typing import Any

from .pipeline import CallSignalPipeline
from .synthetic import SIGNAL_NAMES, labelled_transcripts


def _safe_divide(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * percentile)))
    return ordered[index]


def evaluate(records: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    records = records or labelled_transcripts()
    pipeline = CallSignalPipeline()
    outputs = [pipeline.process_record(record) for record in records]

    per_signal: dict[str, dict[str, float | int]] = {}
    for signal in SIGNAL_NAMES:
        tp = fp = fn = tn = 0
        for record, output in zip(records, outputs):
            expected = bool(record["labels"][signal])
            predicted = bool(output["extraction"]["signals"][signal]["present"])
            if expected and predicted:
                tp += 1
            elif predicted and not expected:
                fp += 1
            elif expected and not predicted:
                fn += 1
            else:
                tn += 1
        precision = _safe_divide(tp, tp + fp)
        recall = _safe_divide(tp, tp + fn)
        per_signal[signal] = {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(_safe_divide(2 * precision * recall, precision + recall), 4),
        }

    macro_precision = statistics.mean(item["precision"] for item in per_signal.values())
    macro_recall = statistics.mean(item["recall"] for item in per_signal.values())
    macro_f1 = statistics.mean(item["f1"] for item in per_signal.values())

    non_escalation = [
        output
        for record, output in zip(records, outputs)
        if not record["labels"]["escalation"]
    ]
    false_escalations = sum(
        bool(output["extraction"]["signals"]["escalation"]["present"])
        for output in non_escalation
    )
    total_claims = sum(output["grounding"]["total_claims"] for output in outputs)
    unsupported_claims = sum(output["grounding"]["unsupported_claims"] for output in outputs)
    latencies = [output["latency_ms"] for output in outputs]
    costs = [output["estimated_cost_usd"] for output in outputs]

    return {
        "dataset": {
            "transcripts": len(records),
            "source": "deterministic synthetic labelled transcripts",
        },
        "signal_metrics": per_signal,
        "macro_precision": round(macro_precision, 4),
        "macro_recall": round(macro_recall, 4),
        "macro_f1": round(macro_f1, 4),
        "adverse_event_recall": per_signal["adverse_event"]["recall"],
        "false_escalation_rate": round(_safe_divide(false_escalations, len(non_escalation)), 4),
        "grounding": {
            "total_claims": total_claims,
            "unsupported_claims": unsupported_claims,
            "unsupported_claim_rate": round(_safe_divide(unsupported_claims, total_claims), 4),
        },
        "review_queue": {
            "queued": len(pipeline.review_queue),
            "items": pipeline.review_queue.items(),
        },
        "latency_ms": {
            "mean": round(statistics.mean(latencies), 3),
            "p50": round(_percentile(latencies, 0.50), 3),
            "p95": round(_percentile(latencies, 0.95), 3),
            "max": round(max(latencies), 3),
        },
        "estimated_cost_usd": {
            "total": round(sum(costs), 6),
            "mean_per_transcript": round(statistics.mean(costs), 6),
        },
        "outputs": outputs,
    }
