# Warranty Claims Platform

An end-to-end extended-warranty and shipping-protection platform: checkout
quoting, policy issuance, claims intake and adjudication, repair-vendor
routing with an SLA clock, and operations metrics that tie customer trust to
unit economics. Python standard library only; runs fully offline.

Design principle: **deterministic rules decide eligibility, retrieval supplies
the cited clause, and anything that cannot be confirmed pauses for a human**
instead of being guessed into an approval or a denial.

## Architecture

```
checkout quote ──► policy issuance ──► policy text ──► rule parser ──► structured rules + clauses
                                                              │
claim payload ──► ingestion/validation ──► fraud scoring ──► decisioning ──► route
                                                              │               │
                                          hybrid clause retrieval (BM25 + TF-IDF, rank fusion)
                                                                              ▼
                              AUTO_APPROVE ──► vendor routing + SLA due time
                              REQUEST_EVIDENCE / HUMAN_REVIEW (paused) / DENY (cited clause)
                                                                              │
                                                              ops metrics + labelled eval
```

| Module | Responsibility |
| --- | --- |
| `warranty/policy.py` | Parses manufacturer/plan terms into covered/excluded perils, deductible, payout cap, claim window, required evidence and citable clauses. Exclusions win over coverage mentions; unextractable terms become parse warnings. |
| `warranty/retrieval.py` | Hybrid BM25 + TF-IDF retrieval over policy clauses with reciprocal-rank fusion, so every decision can cite the clause it relied on. |
| `warranty/claims.py` | Claim ingestion: required-field validation, peril normalisation (aliases such as "cracked screen" → `screen crack`), date/timestamp parsing. |
| `warranty/fraud.py` | Fraud/abuse signals: duplicate claim, repeat claimant, impossible timeline, amount above product price, unverified invoice, early high-value claim, description mismatch. Signals route claims; they never deny alone. |
| `warranty/decision.py` | Deterministic eligibility: excluded peril or expired window → deny with citation; missing evidence → request evidence; unknown peril, missing policy, high fraud score or over-cap amount → pause for human review; clean covered claim → auto-approve with deductible applied. |
| `warranty/routing.py` | Repair-vendor selection by category, region, capacity and quality-adjusted cost, with an SLA due timestamp. |
| `warranty/platform.py` | Quoting (category base rate × term × risk loading), policy issuance, claim submission and ops metrics. |
| `warranty/evalset.py` | Deterministic 40-case labelled evaluation set. |

## Decision routes

- **AUTO_APPROVE** — covered peril, inside claim window, evidence complete,
  low fraud score, within payout cap. Payout = amount − deductible, capped.
  A repair vendor is assigned with an SLA due time.
- **REQUEST_EVIDENCE** — required evidence missing, or medium fraud score.
- **HUMAN_REVIEW** — coverage cannot be confirmed (unknown peril, no policy
  on record, invalid payload), high fraud score, impossible timeline, or
  amount above the payout cap needing sign-off. The claim pauses; it is
  never auto-denied on suspicion.
- **DENY** — excluded peril or incident outside the claim window, always
  with the cited clause.

## Results (40-case labelled eval)

Eval mix: 10 clean, 5 excluded peril, 5 expired window, 5 missing evidence,
5 high-fraud, 5 unconfirmable coverage, 5 over payout cap.

| Metric | Value |
| --- | --- |
| Routing accuracy | 1.0 |
| False-approve rate | 0.0 |
| Auto-approval rate | 0.25 |
| Human-review rate | 0.375 |
| Median time-to-decision | 22.5 min (simulated handling times) |
| Cost per claim | $5.10 (simulated handling costs) |
| Total payouts | $3,350 |
| Loss-ratio proxy (payouts / premiums) | 0.423 |

Sample decisions from the CLI demo: clean screen-crack claim auto-approved
($295 payout after deductible, vendor assigned); cosmetic damage denied with
clause citation; water damage (not listed as covered or excluded) paused for
human review; duplicate high-fraud claim paused with score 90.

## Run

```bash
python3 main.py                       # quote, issuance, sample decisions, eval
python3 -m unittest discover -s tests # 19 tests
```

## Notes

- All data is synthetic and deterministic; handling costs/times and vendor
  parameters are simulated constants in `warranty/decision.py` and
  `warranty/routing.py`, intended to be replaced by measured values.
- The rule parser is deliberately conservative: terms it cannot extract are
  surfaced as parse warnings so decisioning can pause rather than assume.
