"""Finance-ops agent: AP three-way match + AR collections, with eval.

LLM-style ambiguity is handled by deterministic typed rules for money decisions:
clean in-budget invoices auto-approve, everything else holds for human review
with evidence. Collections transcripts extract promise-to-pay / dispute /
escalation. The eval reports decision accuracy, false-approve rate and
agentic leverage (accepted agent decisions per human-review minute).
"""
import re


def review_invoice(inv):
    """inv keys: amount, po_amount, receipt_amount, duplicate, vendor_verified, budget_limit."""
    reasons = []
    if inv.get("duplicate"):
        reasons.append("duplicate invoice")
    if not inv.get("vendor_verified", True):
        reasons.append("vendor not verified")
    if inv["amount"] != inv["po_amount"]:
        reasons.append(f"price variance vs PO ({inv['amount']} != {inv['po_amount']})")
    if inv["amount"] != inv["receipt_amount"]:
        reasons.append(f"quantity/value mismatch vs receipt ({inv['amount']} != {inv['receipt_amount']})")
    if inv["amount"] > inv.get("budget_limit", float("inf")):
        reasons.append("over budget limit")
    decision = "APPROVE" if not reasons else "HOLD_FOR_REVIEW"
    return {"invoice_id": inv["id"], "decision": decision, "evidence": reasons,
            "audit": {"three_way_match": not reasons, "human_review_required": bool(reasons)}}


PROMISE = re.compile(r"(pay|payment).{0,30}(tomorrow|monday|tuesday|wednesday|thursday|friday|next week|\d{1,2} (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec))", re.I)
DISPUTE = re.compile(r"(dispute|wrong|incorrect|never received|damaged|refund)", re.I)
ESCALATE = re.compile(r"(lawyer|legal|stop calling|harassment|manager)", re.I)


def collections_outcome(transcript):
    if ESCALATE.search(transcript):
        return {"outcome": "ESCALATE_TO_HUMAN", "promise": None}
    if DISPUTE.search(transcript):
        return {"outcome": "DISPUTE_LOGGED", "promise": None}
    m = PROMISE.search(transcript)
    if m:
        return {"outcome": "PROMISE_TO_PAY", "promise": m.group(0)}
    return {"outcome": "FOLLOW_UP_SCHEDULED", "promise": None}


def labelled_cases():
    cases = []
    for i in range(10):
        cases.append(({"id": f"clean-{i}", "amount": 1000, "po_amount": 1000,
                       "receipt_amount": 1000, "budget_limit": 5000}, "APPROVE"))
    for i in range(5):
        cases.append(({"id": f"dup-{i}", "amount": 1000, "po_amount": 1000,
                       "receipt_amount": 1000, "duplicate": True, "budget_limit": 5000}, "HOLD_FOR_REVIEW"))
    for i in range(5):
        cases.append(({"id": f"variance-{i}", "amount": 1200, "po_amount": 1000,
                       "receipt_amount": 1200, "budget_limit": 5000}, "HOLD_FOR_REVIEW"))
    for i in range(5):
        cases.append(({"id": f"over-{i}", "amount": 9000, "po_amount": 9000,
                       "receipt_amount": 9000, "budget_limit": 5000}, "HOLD_FOR_REVIEW"))
    for i in range(5):
        cases.append(({"id": f"unverified-{i}", "amount": 500, "po_amount": 500,
                       "receipt_amount": 500, "vendor_verified": False, "budget_limit": 5000}, "HOLD_FOR_REVIEW"))
    return cases


def run_eval(review_minutes_per_hold=2.0):
    cases = labelled_cases()
    results = [review_invoice(inv) for inv, _ in cases]
    correct = sum(r["decision"] == expected for r, (_, expected) in zip(results, cases))
    false_approve = sum(r["decision"] == "APPROVE" and expected != "APPROVE"
                        for r, (_, expected) in zip(results, cases))
    holds = sum(r["decision"] == "HOLD_FOR_REVIEW" for r in results)
    accepted = sum(r["decision"] == "APPROVE" for r in results)
    review_minutes = holds * review_minutes_per_hold
    return {
        "cases": len(cases),
        "accuracy": round(correct / len(cases), 3),
        "false_approve_rate": round(false_approve / len(cases), 3),
        "auto_approved": accepted,
        "held_for_review": holds,
        "agentic_leverage_accepted_per_review_minute": round(accepted / review_minutes, 3) if review_minutes else None,
        "results": results,
    }
