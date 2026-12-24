# Compliant Call Signal Platform

A Python platform that converts healthcare and life-sciences call transcripts
into structured, source-backed operational records. It is designed for the gap
between a completed conversation and a reliable system of record: important
nuance is extracted with evidence, safety-sensitive items are routed for human
review, and unsupported summary claims are blocked before CRM write-back.

The implementation uses only the Python standard library and runs fully
offline. Deterministic rules are used for safety-critical detection so behaviour
is inspectable, reproducible, and testable.

## Capabilities

- **Transcript ingestion**
  - Speaker-labelled text and JSONL input
  - Speaker normalisation for agent/caller-style labels
  - Character-offset preservation for exact evidence citations
  - Validation for empty or malformed transcripts
- **Structured signal extraction**
  - Intent classification
  - Possible adverse events
  - Off-label inquiries
  - Medical-information requests
  - Escalation requests
  - Follow-up actions
  - Prior-authorization and coverage support
  - Enrollment support
  - Adherence and refill behaviour
  - Sentiment and uncertainty indicators
  - Caller-only signal detection, so agent scripts do not create caller signals
  - Negation handling for common safety phrases
- **Grounding and claim control**
  - Summary claims are generated only from extracted signals
  - Every claim requires at least one exact transcript-span citation
  - Citation offsets and text are validated against the source transcript
  - Unsupported claims block CRM write-back
- **Drug-name verification**
  - Approved-name matching from a configurable list
  - Sound-alike detection using sequence similarity
  - Unknown product-like mentions routed for verification
  - Evidence span retained for every finding
- **Human review routing**
  - Safety, compliance, and quality queues
  - Priority scoring based on adverse events, off-label questions, escalation,
    drug-name uncertainty, and unsupported claims
  - In-memory priority queue for local workflows and tests
- **CRM-ready output**
  - Intent, signals, follow-ups, sentiment, uncertainty, drug-name findings,
    grounded claims, review state, and source metadata
  - Explicit `ready_to_write` or `blocked_for_review` status
- **Evaluation harness**
  - 40 deterministic synthetic labelled transcripts
  - Per-signal precision, recall, and F1
  - Adverse-event recall
  - False-escalation rate
  - Unsupported-claim rate
  - Review-queue volume
  - Mean, p50, p95, and maximum latency
  - Estimated processing cost per transcript

## Architecture

```text
Transcript text / JSONL
        |
        v
Ingestion and offset-preserving turn parsing
        |
        +------------------------------+
        |                              |
        v                              v
Caller signal extraction       Drug-name verification
        |                              |
        v                              |
Grounded claim generation              |
        |                              |
        +--------------+---------------+
                       |
                       v
              Review decision
                       |
                       v
       CRM-ready record + review queue
```

### Modules

| Module | Responsibility |
| --- | --- |
| `ingestion.py` | Text/JSONL parsing, speaker normalisation, offset preservation |
| `extraction.py` | Intent and structured signal extraction with evidence spans |
| `grounding.py` | Claim generation and exact citation validation |
| `drug_names.py` | Approved-list, sound-alike, and unknown-name checks |
| `review.py` | Review priority, queue selection, and queue ordering |
| `crm.py` | CRM-ready record construction and write-status control |
| `pipeline.py` | End-to-end orchestration, latency, and cost estimate |
| `synthetic.py` | Deterministic labelled evaluation transcripts |
| `evaluation.py` | Precision/recall, safety, grounding, latency, and cost metrics |

## Quick start

Run the demo and full evaluation:

```bash
python3 main.py
```

Run only the demo transcript:

```bash
python3 main.py --demo-only
```

Process a JSONL file:

```bash
python3 main.py --input data/sample_transcripts.jsonl
```

Outputs are written to `results/`:

- `demo_output.json`
- `eval_report.json`
- `processed_transcripts.json` when `--input` is used

## Input format

Speaker-labelled text:

```text
AGENT: Thank you for calling. How can I help today?
CALLER: I developed a rash after starting Cardivane. Please follow up tomorrow.
AGENT: I will document that and route it for safety review.
```

JSONL records may contain either `transcript`/`text` or structured `turns`:

```json
{"call_id": "call-001", "transcript": "CALLER: I need dosing information."}
```

```json
{
  "call_id": "call-002",
  "turns": [
    {"speaker": "agent", "text": "How can I help?"},
    {"speaker": "caller", "text": "Please check my prior authorization."}
  ]
}
```

## Example behaviour

For a caller who reports a rash, requests medical information, and asks for a
follow-up, the platform produces:

- Intent: `adverse_event_report`
- Signals: adverse event, medical-information request, follow-up required
- Grounded claims with exact transcript citations
- Review queue: `safety_review`
- Priority: `critical`
- CRM status: `blocked_for_review`

Clean calls with no safety, compliance, drug-name, or grounding concerns are
marked `ready_to_write`.

## Evaluation results

The bundled evaluation set contains 40 synthetic transcripts covering clean
calls, possible adverse events, off-label inquiries, medical-information
requests, coverage support, enrollment, adherence, escalation, drug-name
verification, negation, and paraphrased safety language.

Latest local run:

| Metric | Result |
| --- | ---: |
| Transcripts | 40 |
| Macro precision | 1.0000 |
| Macro recall | 1.0000 |
| Macro F1 | 1.0000 |
| Adverse-event recall | 1.0000 |
| False-escalation rate | 0.0000 |
| Unsupported-claim rate | 0.0000 |
| Review queue | 19 |
| Mean latency | approximately 0.5 ms |
| p95 latency | under 1 ms |
| Estimated cost / transcript | $0.000058 |

These figures measure deterministic behaviour on a small synthetic set. They
are regression and design-validation metrics, not evidence of clinical,
regulatory, or production performance. Real deployment requires validation on
representative, consented, de-identified data; approved terminology and policy
configuration; privacy and retention controls; and human safety review.

## Tests

With `pytest` available:

```bash
python3 -m pytest tests -q
```

The tests cover ingestion offsets, caller-only extraction, negation, grounded
claims, unsupported-claim blocking, drug-name sound-alikes, review routing,
clean-call CRM readiness, and evaluation thresholds.

## Design principles

1. **Evidence before summary** — operational claims must cite source spans.
2. **Safety before automation** — uncertain or sensitive items route to people.
3. **Deterministic guardrails** — critical checks remain inspectable and stable.
4. **No silent write-back** — blocked records carry explicit review reasons.
5. **Measure continuously** — extraction, grounding, escalation, latency, and
   cost are reported together rather than as isolated accuracy numbers.
