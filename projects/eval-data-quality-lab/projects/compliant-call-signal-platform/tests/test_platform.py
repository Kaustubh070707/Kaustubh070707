import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from call_signal.evaluation import evaluate
from call_signal.grounding import Claim, check_claims
from call_signal.ingestion import parse_transcript
from call_signal.models import Span
from call_signal.pipeline import CallSignalPipeline
from call_signal.synthetic import labelled_transcripts


def test_ingestion_preserves_offsets_and_speakers():
    transcript = parse_transcript(
        "call-1",
        "AGENT: Hello\nCALLER: I developed a rash after taking Cardivane.",
    )
    assert [turn.speaker for turn in transcript.turns] == ["agent", "caller"]
    for turn in transcript.turns:
        assert transcript.text[turn.start : turn.end].endswith(turn.text)


def test_safety_signal_grounding_and_review_queue():
    output = CallSignalPipeline().process_record(
        {
            "call_id": "call-2",
            "transcript": "CALLER: I developed swelling after taking Cardivane. Please follow up tomorrow.",
        }
    )
    assert output["extraction"]["signals"]["adverse_event"]["present"] is True
    assert output["grounding"]["unsupported_claim_rate"] == 0.0
    assert output["review"]["queue"] == "safety_review"
    assert output["crm_record"]["write_status"] == "blocked_for_review"
    claim = output["grounding"]["claims"][0]
    citation = claim["citations"][0]
    assert output["transcript"]["text"][citation["start"] : citation["end"]] == citation["text"]


def test_agent_language_does_not_create_caller_signal():
    output = CallSignalPipeline().process_record(
        {
            "call_id": "call-3",
            "transcript": "AGENT: I can explain adverse event reporting.\nCALLER: Thank you, that is helpful.",
        }
    )
    assert output["extraction"]["signals"]["adverse_event"]["present"] is False


def test_drug_name_sound_alike_requires_review():
    output = CallSignalPipeline().process_record(
        {
            "call_id": "call-4",
            "transcript": "CALLER: I am taking Cardivain 10 mg and need dosing information.",
        }
    )
    findings = output["drug_name_findings"]
    assert any(
        finding["mention"] == "Cardivain"
        and finding["status"] == "sound_alike_review"
        and finding["matched_approved_name"] == "Cardivane"
        for finding in findings
    )
    assert output["review"]["required"] is True


def test_unsupported_claim_blocks_crm_write():
    transcript = parse_transcript("call-5", "CALLER: Thank you for your help.")
    result = check_claims(
        transcript,
        [Claim("claim-x", "An unsupported statement.", [Span(0, 4, "nope")], False, "")],
    )
    assert result["unsupported_claim_rate"] == 1.0
    assert result["crm_write_allowed"] is False


def test_clean_call_is_ready_for_crm():
    output = CallSignalPipeline().process_record(
        {
            "call_id": "call-6",
            "transcript": "CALLER: Thank you, everything is resolved.",
        }
    )
    assert output["review"]["required"] is False
    assert output["crm_record"]["write_status"] == "ready_to_write"


def test_evaluation_dataset_and_metrics():
    records = labelled_transcripts()
    assert len(records) >= 30
    report = evaluate(records)
    assert report["dataset"]["transcripts"] == len(records)
    assert report["adverse_event_recall"] >= 0.95
    assert report["macro_precision"] >= 0.85
    assert report["macro_recall"] >= 0.85
    assert report["false_escalation_rate"] <= 0.05
    assert report["grounding"]["unsupported_claim_rate"] == 0.0
    assert report["latency_ms"]["p95"] >= report["latency_ms"]["p50"]
    assert report["estimated_cost_usd"]["mean_per_transcript"] > 0


def test_negated_safety_language_is_not_flagged():
    output = CallSignalPipeline().process_record(
        {
            "call_id": "call-7",
            "transcript": "CALLER: I have no side effects and I am not asking about off-label use.",
        }
    )
    assert output["extraction"]["signals"]["adverse_event"]["present"] is False
    assert output["extraction"]["signals"]["off_label"]["present"] is False
