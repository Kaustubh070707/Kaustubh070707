# Finance Operations Agent Platform

End-to-end back-office automation platform: ERP history analysis, accounts
payable, accounts receivable collections, bank reconciliation and expense
policy checks, with an eval harness measuring accuracy, false-approve rate
and agentic leverage (accepted agent decisions per human-review minute).

Design principle: **foundations first, then autonomy.** Deterministic rules
decide money movement; agents prepare evidence; humans own sign-off. Every
decision carries an audit record with reasons.

## Modules

1. **ERP automation analysis** — 24 months of transaction history (14,400
   rows) ranked by volume x manual-touch rate: accounts payable (85% manual)
   and AR collections (78%) are "automate first", payroll (16%) is
   "leave manual". Automate where the data says, not where the hype says.
2. **Accounts payable** — three-way match (invoice vs PO vs goods receipt),
   duplicate/budget/vendor checks, sign-off gates. Clean in-budget invoices
   auto-approve; exceptions hold with evidence.
3. **AR collections** — promise-to-pay / dispute / escalation extraction from
   call and message transcripts, ledger tracking broken promises and
   repeat-risk escalation.
4. **Bank reconciliation** — amount+reference matching with unmatched items
   explained on both sides; auto-match rate reported.
5. **Expense policy** — receipt, limit, category and duplicate checks.
6. **HTTP API + ops dashboard** — `api.py` serves a dashboard and JSON
   endpoints (`/invoice`, `/expense`, `/collections`, `/reconcile`, `/report`).

## Results

- AP eval: accuracy 1.0, false-approve rate 0.0 on 30 labelled cases
  (10 auto-approved, 20 held for review)
- Agentic leverage: 0.25 accepted decisions per human-review minute
- Reconciliation demo auto-match rate: 0.878

## Run

```bash
python3 platform.py     # full platform report as JSON
python3 api.py 8080     # dashboard at http://127.0.0.1:8080/
python3 -m pytest tests # or run test functions directly
docker build -t finance-ops . && docker run -p 8080:8080 finance-ops
```

Python standard library only, fully offline, deterministic synthetic data.
Skills demonstrated: Python, data pipelines, deterministic decisioning,
agent workflows with approval gates, eval harnesses, API design, Docker.
