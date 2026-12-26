# Agent Reliability Platform

Production agents fail in conversations, not in dashboards. This platform
mines those failures, keeps user memory grounded, and runs growth
experiments as measured bets. Python standard library only; runs offline.

Design principle: **every finding keeps its evidence, every memory keeps
its source, and nothing is promoted without measured proof.**

## Modules

1. **Failure mining** (`src/agent_reliability/failures.py`) — deterministic
   detectors over conversation turns: unsupported claims ("guaranteed"),
   prices quoted without disclosure, tool errors with no recovery,
   repetition loops, user frustration and silent abandonment. Each finding
   carries the exact turn index and evidence text, severity-weighted into
   a conversation score.
2. **Grounded memory graph** (`memory.py`) — user facts as
   (subject, predicate, value) triples with source turn and timestamp.
   A newer fact supersedes a contradictory older one (kept for audit,
   never served), duplicate writes are no-ops, and stale facts are flagged
   instead of silently used for personalisation.
3. **Experiment loop** (`experiments.py`) — each growth bet declares a
   hypothesis, a conversion threshold and a minimum sample size. Bets are
   promoted to permanent automations only when they clear the threshold
   with enough samples; the rest are killed with evidence attached.
4. **Pipeline quality gates** (`pipeline_quality.py`) — schema-drift,
   freshness-SLA, volume-anomaly and null-rate checks scoring each batch
   PASS / REVIEW / QUARANTINE with reasons; bad batches are quarantined
   with evidence, never silently dropped.
5. **Labelled eval** (`evalset.py`) — hand-labelled conversations scoring
   detector precision/recall, so a detector change that starts crying
   wolf fails the eval before it reaches production data.

## Results

- Failure-mining eval: precision 1.0, recall 1.0 on the labelled set.
- Demo conversation scores findings across unsupported claim, missing
  disclosure, unrecovered tool error and user frustration, each with
  turn-level evidence (`results/demo_output.json`).
- Memory demo: a language-preference contradiction resolves to the newest
  fact while the audit trail keeps both writes.

## Run

```bash
python3 main.py                       # demo report as JSON
python3 -m unittest discover -s tests # 10 tests
```

Skills demonstrated: Python, LLM/agent evaluation, conversation analytics,
knowledge-graph memory, data pipelines, experiment design, audit trails.
