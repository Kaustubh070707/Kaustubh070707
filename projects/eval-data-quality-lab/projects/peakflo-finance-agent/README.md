# Finance Agent: foundations first, then autonomy

Built around the problems Peakflo leadership discusses publicly: AI pilots stall
when teams skip foundations (connected systems, real financial context,
sign-off gates, captured judgment, honest measurement), agents should move
from tools to teammates across invoice-to-cash and procure-to-pay, and success
is **agentic leverage = accepted agent work / human review time**.

## What it does

1. **Ask ERP data what to automate next** — analyses 24 months of synthetic ERP
   transactions (11,520 rows) and ranks workflows by volume x manual-touch
   rate. Result: accounts payable (82% manual) and AR collections (74% manual)
   are "automate first"; payroll (18% manual) is "leave manual". Automate where
   the data says, not where the hype says.
2. **AP three-way match with sign-off gates** — invoice vs PO vs goods receipt,
   duplicate/budget/vendor checks. Clean in-budget invoices auto-approve;
   exceptions hold for human review with evidence. On 30 labelled cases:
   10 auto-approved, 20 held, false-approve rate 0.0.
3. **Collections with full context** — transcript outcomes (promise-to-pay,
   dispute, escalation) update a ledger that tracks broken promises and
   escalates repeat-risk accounts instead of blindly re-promising.

## Measurement

Agentic leverage on the AP eval: **0.25 accepted decisions per human-review
minute** (10 accepted / 40 review minutes at 2 min per hold), false-approve
rate 0.0. Agents prepare evidence; humans own sign-off.

## Run

```bash
python3 agent.py
```

Python standard library only, fully offline, deterministic synthetic data.
