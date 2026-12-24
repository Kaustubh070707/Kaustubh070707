# Eval & Data Quality Lab

Four small, reproducible systems built around one idea: **show the evidence,
refuse rather than guess, and keep an audit trail.**

1. **Retrieval benchmark harness** (`src/lab/benchmark.py`) — 30 hand-labelled
   tasks with frozen ground truth, three providers (keyword, TF-IDF, hybrid
   reciprocal-rank fusion), scored on correctness, cost and latency as separate
   axes. Every cell keeps an audit record (request, response, judge verdict,
   latency, cost) in `results/benchmark-audit.jsonl`, and a drift check compares
   two runs cell by cell. Runs fully offline, no API keys.
2. **Episode QA gate** (`src/lab/episode_qa.py`) — quality gate for multimodal
   robot demonstration episodes (camera timestamps, joint/action vectors,
   tactile/force). Checks stream alignment, timestamp gaps/drift, NaNs, frozen
   tactile channels and action spikes; scores each episode and assigns
   PASS / REVIEW / EXCLUDE with quarantine reasons and a versioned release
   manifest. Bad episodes are quarantined with reasons, never silently dropped.
3. **KYB case-review agent** (`src/lab/kyb.py`) — deterministic policy rules
   over synthetic merchant cases returning Approve / Review / Reject with
   evidence, reason codes, a full audit trail and a human-override path.
   Ships with a 30-case labelled eval set reporting accuracy and
   false-approve rate.

4. **Finance-ops agent** (`src/lab/finance_ops.py`) — AP three-way match
   (invoice vs PO vs receipt, duplicate/budget/vendor checks; clean in-budget
   invoices auto-approve, exceptions hold for human review with evidence) plus
   AR collections transcript outcomes (promise-to-pay, dispute, escalation).
   Eval reports accuracy, false-approve rate and agentic leverage (accepted
   agent decisions per human-review minute).

## Results (from `python3 main.py`)

| Provider | Precision@1 | Precision@3 | Median latency (ms) | Total cost (USD) |
| --- | --- | --- | --- | --- |
| keyword | 0.9 | 0.9 | 0.277 | 0.003 |
| tfidf | 0.9 | 0.9 | 0.154 | 0.006 |
| hybrid | 0.9 | 0.9 | 0.441 | 0.009 |

- Episode QA demo: 3 PASS, 4 REVIEW, 1 EXCLUDE of 8 episodes (3 clean,
  5 intentionally corrupted: timestamp jump, NaN joints, frozen tactile,
  action spike, dropped frames).
- KYB eval: accuracy 1.0 on 30 labelled cases, false-approve rate 0.0.
- Finance-ops eval: accuracy 1.0 on 30 labelled cases, false-approve rate 0.0,
  agentic leverage 0.25 accepted decisions per human-review minute.

## Run

```bash
python3 main.py          # writes results/leaderboard.md and JSON reports
python3 -m pytest tests  # or run the test functions directly
```

Python standard library only.

## Why

Built while researching YC startups working on agent evaluation, robotics data
pipelines and compliance decisioning. The common thread across all three:
labelled ground truth, quality gates before bad inputs reach a model, and
decisions a human can audit afterwards.
