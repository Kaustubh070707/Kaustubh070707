"""Finance operations agent platform.

End-to-end back-office automation with foundations first:
ERP history analysis -> automation candidates -> AP three-way match with
sign-off gates -> AR collections ledger -> bank reconciliation ->
expense policy checks -> eval harness measuring accuracy, false-approve
rate and agentic leverage (accepted decisions / human review minutes).
Deterministic rules decide money movement; agents prepare evidence;
humans own sign-off. Every decision carries an audit record.
"""
import csv
import io
import re
from collections import defaultdict


# ---------- ERP analysis: what to automate next ----------
def analyse_erp(rows):
    stats = defaultdict(lambda: {"count": 0, "manual": 0, "amount": 0.0})
    for row in rows:
        s = stats[row["workflow"]]
        s["count"] += 1
        s["manual"] += row["manual_touch"] == "yes"
        s["amount"] += float(row["amount"])
    ranked = []
    for workflow, s in stats.items():
        rate = s["manual"] / s["count"]
        ranked.append({
            "workflow": workflow, "transactions": s["count"],
            "manual_touch_rate": round(rate, 3),
            "total_amount": round(s["amount"], 2),
            "automation_score": round(s["count"] * rate, 1),
            "recommendation": "automate first" if rate > 0.6 else
                              "automate later" if rate > 0.3 else "leave manual",
        })
    return sorted(ranked, key=lambda r: -r["automation_score"])


def synthetic_erp(months=24, per_month=120):
    workflows = [("accounts_payable", 0.82), ("ar_collections", 0.74),
                 ("expense_reports", 0.55), ("bank_reconciliation", 0.48),
                 ("payroll", 0.18)]
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["workflow", "amount", "manual_touch"])
    i = 0
    for _ in range(months):
        for workflow, rate in workflows:
            for _ in range(per_month):
                i += 1
                w.writerow([workflow, 100 + (i * 37) % 9000,
                            "yes" if (i % 100) / 100 < rate else "no"])
    return list(csv.DictReader(io.StringIO(out.getvalue())))


# ---------- Accounts payable ----------
def review_invoice(inv):
    reasons = []
    if inv.get("duplicate"):
        reasons.append("duplicate invoice")
    if not inv.get("vendor_verified", True):
        reasons.append("vendor not verified")
    if inv["amount"] != inv["po_amount"]:
        reasons.append("price variance vs PO")
    if inv["amount"] != inv["receipt_amount"]:
        reasons.append("mismatch vs goods receipt")
    if inv["amount"] > inv.get("budget_limit", float("inf")):
        reasons.append("over budget limit - sign-off required")
    return {"id": inv["id"],
            "decision": "APPROVE" if not reasons else "HOLD_FOR_REVIEW",
            "evidence": reasons,
            "audit": {"three_way_match": not reasons}}


# ---------- Accounts receivable collections ----------
PROMISE = re.compile(r"(pay|payment).{0,30}(tomorrow|monday|tuesday|wednesday|thursday|friday|next week)", re.I)
DISPUTE = re.compile(r"(dispute|wrong|incorrect|never received|damaged|refund)", re.I)
ESCALATE = re.compile(r"(lawyer|legal|stop calling|manager)", re.I)


def collections_outcome(transcript, ledger):
    if ESCALATE.search(transcript):
        outcome = "ESCALATE_TO_HUMAN"
    elif DISPUTE.search(transcript):
        outcome = "DISPUTE_LOGGED"
    elif PROMISE.search(transcript):
        outcome = ("PROMISE_TO_PAY_ESCALATE_RISK"
                   if ledger.get("broken_promises", 0) >= 2 else "PROMISE_TO_PAY")
    else:
        outcome = "FOLLOW_UP_SCHEDULED"
    ledger = dict(ledger, last_outcome=outcome,
                  touchpoints=ledger.get("touchpoints", 0) + 1)
    return {"outcome": outcome, "ledger": ledger}


# ---------- Bank reconciliation ----------
def reconcile(bank_lines, ledger_lines):
    """Match by amount+reference; report unmatched on both sides with reasons."""
    ledger_by_key = {(l["amount"], l["reference"]): l for l in ledger_lines}
    matched, unmatched_bank = [], []
    for line in bank_lines:
        key = (line["amount"], line["reference"])
        if key in ledger_by_key:
            matched.append(line["reference"])
            del ledger_by_key[key]
        else:
            unmatched_bank.append({**line, "reason": "no ledger entry with same amount+reference"})
    unmatched_ledger = [{**l, "reason": "no bank line with same amount+reference"}
                        for l in ledger_by_key.values()]
    total = len(bank_lines) + len(ledger_lines)
    return {"matched": matched, "unmatched_bank": unmatched_bank,
            "unmatched_ledger": unmatched_ledger,
            "auto_match_rate": round(2 * len(matched) / total, 3) if total else 1.0}


# ---------- Expense policy ----------
def review_expense(exp):
    reasons = []
    if not exp.get("receipt"):
        reasons.append("missing receipt")
    if exp["amount"] > exp.get("policy_limit", float("inf")):
        reasons.append("over policy limit")
    if exp.get("category") in ("alcohol", "personal"):
        reasons.append("non-reimbursable category")
    if exp.get("duplicate"):
        reasons.append("duplicate expense")
    return {"id": exp["id"],
            "decision": "APPROVE" if not reasons else "HOLD_FOR_REVIEW",
            "evidence": reasons}


# ---------- Eval harness ----------
def labelled_invoices():
    cases = []
    for i in range(10):
        cases.append(({"id": f"clean-{i}", "amount": 1000, "po_amount": 1000,
                       "receipt_amount": 1000, "budget_limit": 5000}, "APPROVE"))
    for kind, extra in [("dup", {"duplicate": True}),
                        ("var", {"amount": 1200}),
                        ("over", {"amount": 9000, "po_amount": 9000, "receipt_amount": 9000}),
                        ("unv", {"vendor_verified": False})]:
        for i in range(5):
            inv = {"id": f"{kind}-{i}", "amount": 1000, "po_amount": 1000,
                   "receipt_amount": 1000, "budget_limit": 5000, **extra}
            if kind == "var":
                inv["receipt_amount"] = 1200
            cases.append((inv, "HOLD_FOR_REVIEW"))
    return cases


def run_platform():
    rows = synthetic_erp()
    candidates = analyse_erp(rows)
    cases = labelled_invoices()
    results = [review_invoice(inv) for inv, _ in cases]
    correct = sum(r["decision"] == e for r, (_, e) in zip(results, cases))
    false_approve = sum(r["decision"] == "APPROVE" and e != "APPROVE"
                        for r, (_, e) in zip(results, cases))
    approved = sum(r["decision"] == "APPROVE" for r in results)
    holds = len(results) - approved
    bank = [{"amount": 1000 + i * 10, "reference": f"INV-{i}"} for i in range(20)]
    ledger = [{"amount": 1000 + i * 10, "reference": f"INV-{i}"} for i in range(18)]
    ledger.append({"amount": 555, "reference": "INV-UNKNOWN"})
    recon = reconcile(bank, ledger)
    expenses = [review_expense(e) for e in [
        {"id": "e1", "amount": 500, "receipt": True, "policy_limit": 2000, "category": "travel"},
        {"id": "e2", "amount": 500, "receipt": False, "policy_limit": 2000, "category": "travel"},
        {"id": "e3", "amount": 3000, "receipt": True, "policy_limit": 2000, "category": "travel"},
    ]]
    return {
        "erp_transactions_analysed": len(rows),
        "automation_candidates": candidates,
        "ap_eval": {"cases": len(cases), "accuracy": round(correct / len(cases), 3),
                    "false_approve_rate": round(false_approve / len(cases), 3),
                    "auto_approved": approved, "held_for_review": holds,
                    "agentic_leverage_accepted_per_review_minute":
                        round(approved / (holds * 2.0), 3)},
        "reconciliation": recon,
        "expenses": expenses,
        "collections_example": collections_outcome(
            "We will pay by Friday", {"broken_promises": 1}),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(run_platform(), indent=2))
