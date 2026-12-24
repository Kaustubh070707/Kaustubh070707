"""KYB case-review agent: deterministic policy rules + evidence + audit trail.

Agents prepare evidence, humans own the final decision: every decision ships
reason codes and an audit record, and a human override is a first-class input.
"""

RULES = [
    ("sanctions_hit", 100, "Watchlist/sanctions hit present"),
    ("registry_mismatch", 45, "Registry record does not match claimed business"),
    ("shell_company_signals", 40, "Shell-company signals (no employees, nominee director)"),
    ("website_claims_unverifiable", 25, "Website claims cannot be verified"),
    ("document_expired", 20, "Verification document expired"),
    ("address_unverifiable", 15, "Business address cannot be verified"),
]


def review_case(case):
    """Return decision with evidence, reason codes and audit trail."""
    score = 0
    evidence = []
    for flag, points, label in RULES:
        if case.get(flag):
            score += points
            evidence.append({"rule": flag, "points": points, "detail": label})
    decision = "REJECT" if score >= 80 else "REVIEW" if score >= 30 else "APPROVE"
    audit = {
        "case_id": case["id"],
        "decision": decision,
        "risk_score": score,
        "evidence": evidence,
        "human_override": case.get("human_override"),
        "final_decision": case.get("human_override") or decision,
    }
    return audit


def labelled_cases():
    """30 synthetic labelled cases: clean, mismatched, shell, sanctions, fake site."""
    cases = []
    for i in range(10):
        cases.append(({"id": f"clean-{i}"}, "APPROVE"))
    for i in range(6):
        cases.append(({"id": f"mismatch-{i}", "registry_mismatch": True}, "REVIEW"))
    for i in range(5):
        cases.append(({"id": f"shell-{i}", "shell_company_signals": True, "website_claims_unverifiable": True}, "REVIEW"))
    for i in range(4):
        cases.append(({"id": f"sanctions-{i}", "sanctions_hit": True}, "REJECT"))
    for i in range(5):
        cases.append(({"id": f"fake-{i}", "registry_mismatch": True, "shell_company_signals": True,
                       "document_expired": True}, "REJECT"))
    return cases


def run_eval(cases=None):
    cases = cases or labelled_cases()
    results = [review_case(case) for case, _ in cases]
    correct = sum(r["decision"] == expected for r, (_, expected) in zip(results, cases))
    false_approve = sum(r["decision"] == "APPROVE" and expected != "APPROVE"
                        for r, (_, expected) in zip(results, cases))
    return {
        "cases": len(cases),
        "accuracy": round(correct / len(cases), 3),
        "false_approve_rate": round(false_approve / len(cases), 3),
        "results": results,
    }
