"""Command-line demo and evaluation runner."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from call_signal.evaluation import evaluate
from call_signal.ingestion import load_jsonl, parse_transcript
from call_signal.pipeline import CallSignalPipeline
from call_signal.synthetic import labelled_transcripts


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def run_demo() -> dict:
    transcript = parse_transcript(
        "demo-001",
        "\n".join(
            [
                "AGENT: Thank you for calling. How can I help today?",
                "CALLER: I started Cardivane last week and developed a rash. "
                "Please send medical information and follow up tomorrow.",
                "AGENT: I will document that and route it for safety review.",
            ]
        ),
        metadata={"channel": "voice", "language": "en"},
    )
    return CallSignalPipeline().process(transcript)


def main() -> int:
    parser = argparse.ArgumentParser(description="Compliant call signal platform")
    parser.add_argument("--input", type=Path, help="Optional JSONL transcript file")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--demo-only", action="store_true", help="Run one demo transcript")
    args = parser.parse_args()

    demo = run_demo()
    _write_json(args.output_dir / "demo_output.json", demo)
    print("Demo call:", demo["call_id"])
    print("Intent:", demo["extraction"]["intent"])
    print("Review:", demo["review"])
    print("CRM write status:", demo["crm_record"]["write_status"])

    if args.demo_only:
        return 0

    if args.input:
        transcripts = load_jsonl(args.input)
        outputs = CallSignalPipeline().process_many(transcripts)
        _write_json(args.output_dir / "processed_transcripts.json", outputs)
        print(f"Processed {len(outputs)} transcript(s) from {args.input}")
        return 0

    report = evaluate(labelled_transcripts())
    _write_json(args.output_dir / "eval_report.json", report)
    print("\nEvaluation")
    print("Transcripts:", report["dataset"]["transcripts"])
    print("Macro precision:", report["macro_precision"])
    print("Macro recall:", report["macro_recall"])
    print("Macro F1:", report["macro_f1"])
    print("Adverse-event recall:", report["adverse_event_recall"])
    print("False-escalation rate:", report["false_escalation_rate"])
    print("Unsupported-claim rate:", report["grounding"]["unsupported_claim_rate"])
    print("Review queue:", report["review_queue"]["queued"])
    print("Latency mean/p95 ms:", report["latency_ms"]["mean"], report["latency_ms"]["p95"])
    print("Estimated cost per transcript USD:", report["estimated_cost_usd"]["mean_per_transcript"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
