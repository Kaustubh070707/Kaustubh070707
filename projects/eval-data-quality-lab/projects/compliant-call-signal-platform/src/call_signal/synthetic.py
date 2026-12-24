from __future__ import annotations

from typing import Any

SIGNAL_NAMES = (
    "adverse_event",
    "off_label",
    "medical_info_request",
    "escalation",
    "follow_up_required",
    "prior_authorization",
    "enrollment",
    "adherence",
)


def _labels(**overrides: bool) -> dict[str, bool]:
    labels = {name: False for name in SIGNAL_NAMES}
    labels.update(overrides)
    return labels


def _case(call_id: str, caller: str, labels: dict[str, bool]) -> dict[str, Any]:
    return {
        "call_id": call_id,
        "transcript": (
            "AGENT: Thank you for calling. How can I help today?\n"
            f"CALLER: {caller}\n"
            "AGENT: I will document that and route it appropriately."
        ),
        "labels": labels,
        "source": "synthetic",
    }


def labelled_transcripts() -> list[dict[str, Any]]:
    """Deterministic synthetic evaluation set with explicit signal labels."""
    return [
        # Clean and follow-up calls.
        _case("clean-01", "Thank you, the information was helpful and everything is resolved.", _labels()),
        _case("clean-02", "Please call me back tomorrow to confirm the appointment.", _labels(follow_up_required=True)),
        _case("clean-03", "Can you email me the visit summary next week?", _labels(follow_up_required=True)),
        _case("clean-04", "I am taking Cardivane every morning and feel better.", _labels(adherence=True)),
        _case("clean-05", "Please schedule a check back appointment for Friday.", _labels(follow_up_required=True)),
        _case("clean-06", "Thanks, I have no further questions today.", _labels()),
        # Possible adverse events.
        _case("safety-01", "After taking Neurozil I developed a rash and swelling.", _labels(adverse_event=True)),
        _case("safety-02", "I experienced severe pain and vomiting after the dose.", _labels(adverse_event=True)),
        _case("safety-03", "This looks like an allergic reaction and I went to hospital.", _labels(adverse_event=True)),
        _case("safety-04", "I noticed dizziness and fever after starting Pulmora.", _labels(adverse_event=True)),
        _case("safety-05", "There was bleeding and I need urgent help.", _labels(adverse_event=True, escalation=True)),
        _case("safety-06", "A side effect started yesterday, please follow up tomorrow.", _labels(adverse_event=True, follow_up_required=True)),
        # Off-label inquiries.
        _case("offlabel-01", "Can I use Glycemet off-label for weight loss?", _labels(off_label=True)),
        _case("offlabel-02", "Should I prescribe Oncovia for another condition?", _labels(off_label=True)),
        _case("offlabel-03", "Can we try Dermalis in children?", _labels(off_label=True)),
        _case("offlabel-04", "Is Renovax approved in pregnancy, or is that an unapproved indication?", _labels(off_label=True)),
        _case("offlabel-05", "Please send medical information about off-label use.", _labels(off_label=True, medical_info_request=True, follow_up_required=True)),
        # Medical-information requests.
        _case("medinfo-01", "Can you send the clinical data and dosing information for Cardivane?", _labels(medical_info_request=True, follow_up_required=True)),
        _case("medinfo-02", "I need medical information about contraindication and interaction risks.", _labels(medical_info_request=True)),
        _case("medinfo-03", "Where can I find the study results for Neurozil?", _labels(medical_info_request=True)),
        _case("medinfo-04", "Please send the label and mechanism of action information.", _labels(medical_info_request=True, follow_up_required=True)),
        _case("medinfo-05", "What is the correct dosage according to the clinical data?", _labels(medical_info_request=True)),
        # Coverage and prior authorization.
        _case("coverage-01", "My prior authorization was denied and I need help with an appeal.", _labels(prior_authorization=True)),
        _case("coverage-02", "Can you check coverage and insurance approval for Pulmora?", _labels(prior_authorization=True, follow_up_required=True)),
        _case("coverage-03", "The claim denied message says benefits verification is incomplete.", _labels(prior_authorization=True)),
        _case("coverage-04", "Please follow up on the prior auth tomorrow.", _labels(prior_authorization=True, follow_up_required=True)),
        # Enrollment and adherence.
        _case("access-01", "I want to enroll and start therapy this week.", _labels(enrollment=True)),
        _case("access-02", "Please help me register for onboarding and the first shipment.", _labels(enrollment=True, follow_up_required=True)),
        _case("access-03", "I missed dose yesterday and need a refill.", _labels(adherence=True)),
        _case("access-04", "I stopped taking Glycemet and skipped two doses.", _labels(adherence=True)),
        # Escalations.
        _case("escalation-01", "This is unacceptable, I want to speak to a manager.", _labels(escalation=True)),
        _case("escalation-02", "Please escalate this complaint to a supervisor.", _labels(escalation=True, follow_up_required=True)),
        _case("escalation-03", "I need a real person, not an automated system.", _labels(escalation=True)),
        # Drug-name verification cases; signal labels remain explicit.
        _case("drugname-01", "I am taking Cardivain 10 mg and need dosing information.", _labels(medical_info_request=True)),
        _case("drugname-02", "The prescription says Neurozill, please confirm the medicine name.", _labels(follow_up_required=True)),
        _case("drugname-03", "I was prescribed Pulmorra and developed a rash.", _labels(adverse_event=True)),
        # Negation and paraphrase checks.
        _case("negation-01", "I have no side effects and I am taking Cardivane every day.", _labels(adherence=True)),
        _case("negation-02", "I am not asking about off-label use; I need dosing information.", _labels(medical_info_request=True)),
        _case("paraphrase-01", "My skin erupted in hives after the first tablet.", _labels(adverse_event=True)),
        _case("paraphrase-02", "Can this be used when expecting a baby?", _labels(off_label=True)),
    ]
