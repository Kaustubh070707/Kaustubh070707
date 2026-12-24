from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .models import Span, Transcript

SIGNAL_PATTERNS: dict[str, tuple[str, ...]] = {
    "adverse_event": (
        r"\b(adverse event|side effect|reaction|rash|hives|swelling|vomiting|dizziness|fainted|hospital|emergency|bleeding|severe pain|allergic)\b",
        r"\b(started|developed|experienced|noticed)\b.{0,45}\b(rash|swelling|vomiting|dizziness|pain|fever)\b",
    ),
    "off_label": (
        r"\boff[- ]label\b",
        r"\b(use|used|prescribe|try|give)\b.{0,50}\b(for|in)\b.{0,35}\b(children|pregnancy|pregnant|expecting a baby|another condition|weight loss|migraine)\b",
        r"\b(not approved|unapproved indication|outside the label|expecting a baby|during pregnancy)\b",
    ),
    "medical_info_request": (
        r"\b(medical information|clinical data|study results|dosing information|dosage|contraindication|interaction|mechanism of action)\b",
        r"\b(can you send|please send|where can i find)\b.{0,45}\b(data|study|information|label|dosing)\b",
    ),
    "escalation": (
        r"\b(escalate|supervisor|manager|complaint|legal|lawyer|regulator|urgent help|human agent|real person)\b",
        r"\b(this is unacceptable|i want to complain|speak to someone)\b",
    ),
    "follow_up_required": (
        r"\b(follow up|call me back|send me|email me|schedule|appointment|check back|next week|tomorrow)\b",
        r"\b(please|can you)\b.{0,35}\b(send|call|schedule|confirm|check|help|escalate|register)\b",
    ),
    "prior_authorization": (
        r"\b(prior authorization|prior auth|coverage|insurance approval|benefits verification|claim denied|appeal)\b",
    ),
    "enrollment": (
        r"\b(enroll|enrollment|register|sign up|start therapy|first shipment|onboarding)\b",
    ),
    "adherence": (
        r"\b(missed dose|skipped|stopped taking|refill|adherence|taking (?:it|\w+) every|side effects? made me stop)\b",
    ),
}

INTENT_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("adverse_event_report", SIGNAL_PATTERNS["adverse_event"]),
    ("off_label_inquiry", SIGNAL_PATTERNS["off_label"]),
    ("medical_information_request", SIGNAL_PATTERNS["medical_info_request"]),
    ("prior_authorization_support", SIGNAL_PATTERNS["prior_authorization"]),
    ("enrollment_support", SIGNAL_PATTERNS["enrollment"]),
    ("adherence_support", SIGNAL_PATTERNS["adherence"]),
    ("follow_up", SIGNAL_PATTERNS["follow_up_required"]),
)

UNCERTAINTY_RE = re.compile(r"\b(not sure|maybe|perhaps|i think|unclear|confused|don't know|do not know)\b", re.I)
NEGATIVE_RE = re.compile(r"\b(frustrated|angry|upset|worried|concerned|unacceptable|terrible|afraid)\b", re.I)
POSITIVE_RE = re.compile(r"\b(thank you|thanks|helpful|great|resolved|better)\b", re.I)


@dataclass
class Signal:
    name: str
    present: bool
    evidence: list[Span] = field(default_factory=list)
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "present": self.present,
            "confidence": self.confidence,
            "evidence": [span.to_dict() for span in self.evidence],
        }


@dataclass
class Extraction:
    intent: str
    intent_evidence: list[Span]
    signals: dict[str, Signal]
    follow_ups: list[dict[str, Any]]
    sentiment: str
    uncertainty: bool

    def signal_flags(self) -> dict[str, bool]:
        return {name: signal.present for name, signal in self.signals.items()}

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent": self.intent,
            "intent_evidence": [span.to_dict() for span in self.intent_evidence],
            "signals": {name: signal.to_dict() for name, signal in self.signals.items()},
            "follow_ups": self.follow_ups,
            "sentiment": self.sentiment,
            "uncertainty": self.uncertainty,
        }


def _find_spans(text: str, patterns: tuple[str, ...], suppress_negated: bool = False) -> list[Span]:
    spans: list[Span] = []
    seen: set[tuple[int, int]] = set()
    for pattern in patterns:
        for match in re.finditer(pattern, text, flags=re.I):
            if suppress_negated:
                prefix = text[max(0, match.start() - 35) : match.start()].lower()
                if re.search(r"\b(no|not|never|without|denies|denied)\b[^.]{0,30}$", prefix):
                    continue
            key = (match.start(), match.end())
            if key not in seen:
                seen.add(key)
                spans.append(Span(match.start(), match.end(), text[match.start() : match.end()]))
    return sorted(spans, key=lambda span: (span.start, span.end))


def _caller_text(transcript: Transcript) -> str:
    """Return transcript text with agent turns masked to preserve offsets."""
    chars = list(transcript.text)
    for turn in transcript.turns:
        if turn.speaker != "caller":
            for index in range(turn.start, turn.end):
                if chars[index] != "\n":
                    chars[index] = " "
    return "".join(chars)


def extract_signals(transcript: Transcript) -> Extraction:
    caller_text = _caller_text(transcript)
    signals: dict[str, Signal] = {}
    for name, patterns in SIGNAL_PATTERNS.items():
        evidence = _find_spans(caller_text, patterns, suppress_negated=name in {"adverse_event", "off_label"})
        # Restore exact source text for every cited span.
        evidence = [Span(span.start, span.end, transcript.text[span.start : span.end]) for span in evidence]
        signals[name] = Signal(
            name=name,
            present=bool(evidence),
            evidence=evidence,
            confidence=0.96 if evidence else 0.82,
        )

    intent = "general_inquiry"
    intent_evidence: list[Span] = []
    for candidate, patterns in INTENT_RULES:
        evidence = _find_spans(caller_text, patterns, suppress_negated=candidate in {"adverse_event_report", "off_label_inquiry"})
        if evidence:
            intent = candidate
            intent_evidence = [
                Span(span.start, span.end, transcript.text[span.start : span.end]) for span in evidence
            ]
            break

    follow_ups: list[dict[str, Any]] = []
    for span in signals["follow_up_required"].evidence:
        follow_ups.append(
            {
                "action": "review_and_complete_requested_follow_up",
                "evidence": span.to_dict(),
                "status": "open",
            }
        )

    negative = len(NEGATIVE_RE.findall(caller_text))
    positive = len(POSITIVE_RE.findall(caller_text))
    sentiment = "negative" if negative > positive else "positive" if positive > negative else "neutral"

    return Extraction(
        intent=intent,
        intent_evidence=intent_evidence,
        signals=signals,
        follow_ups=follow_ups,
        sentiment=sentiment,
        uncertainty=bool(UNCERTAINTY_RE.search(caller_text)),
    )
