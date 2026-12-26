"""Data-pipeline quality gates: schema drift, freshness, volume anomalies.

Every batch is scored PASS / REVIEW / QUARANTINE with reasons attached.
Bad batches are quarantined with evidence, never silently dropped, so a
downstream model or dashboard never trains on data nobody inspected.
"""
from dataclasses import dataclass, field


@dataclass
class BatchReport:
    verdict: str  # PASS | REVIEW | QUARANTINE
    reasons: list = field(default_factory=list)


def check_schema(expected: dict, actual: dict) -> list:
    """expected/actual: column -> type name. Returns drift reasons."""
    reasons = []
    for col, typ in expected.items():
        if col not in actual:
            reasons.append(f"missing column: {col}")
        elif actual[col] != typ:
            reasons.append(f"type drift: {col} {typ} -> {actual[col]}")
    for col in actual:
        if col not in expected:
            reasons.append(f"unexpected column: {col}")
    return reasons


def check_freshness(last_event_ts: float, now_ts: float, sla_seconds: float) -> list:
    lag = now_ts - last_event_ts
    if lag > sla_seconds:
        return [f"freshness SLA breached: lag {lag:.0f}s > {sla_seconds:.0f}s"]
    return []


def check_volume(row_count: int, history: list, z_limit: float = 3.0) -> list:
    if len(history) < 3:
        return []
    mean = sum(history) / len(history)
    var = sum((x - mean) ** 2 for x in history) / len(history)
    std = var ** 0.5
    if std == 0:
        return [] if row_count == mean else [f"volume changed from constant {mean:.0f} to {row_count}"]
    z = abs(row_count - mean) / std
    if z > z_limit:
        return [f"volume anomaly: {row_count} rows vs mean {mean:.0f} (z={z:.1f})"]
    return []


def check_nulls(null_rates: dict, max_rate: float = 0.05) -> list:
    return [f"null rate {rate:.1%} in {col} exceeds {max_rate:.0%}"
            for col, rate in null_rates.items() if rate > max_rate]


def evaluate_batch(expected_schema, actual_schema, last_event_ts, now_ts,
                   sla_seconds, row_count, volume_history, null_rates) -> BatchReport:
    hard = check_schema(expected_schema, actual_schema)
    soft = (check_freshness(last_event_ts, now_ts, sla_seconds)
            + check_volume(row_count, volume_history)
            + check_nulls(null_rates))
    if hard:
        return BatchReport("QUARANTINE", hard + soft)
    if soft:
        return BatchReport("REVIEW", soft)
    return BatchReport("PASS", [])
