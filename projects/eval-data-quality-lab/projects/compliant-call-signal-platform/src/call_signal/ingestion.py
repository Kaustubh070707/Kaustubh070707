from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable

from .models import Transcript, Turn

_TURN_RE = re.compile(r"^(AGENT|CALLER|HCP|PATIENT|REPRESENTATIVE|SYSTEM)\s*:\s*(.*)$", re.I)
_SPEAKER_ALIASES = {
    "hcp": "caller",
    "patient": "caller",
    "representative": "agent",
}


def _normalise_speaker(value: str) -> str:
    speaker = value.strip().lower()
    return _SPEAKER_ALIASES.get(speaker, speaker)


def parse_transcript(call_id: str, raw_text: str, metadata: dict[str, Any] | None = None) -> Transcript:
    """Parse speaker-labelled text while preserving character offsets.

    Unlabelled input is accepted as a single caller turn. Empty transcripts are
    rejected because downstream safety checks cannot cite evidence from them.
    """
    if not raw_text or not raw_text.strip():
        raise ValueError("transcript text must not be empty")

    lines = raw_text.strip().splitlines()
    parsed: list[tuple[str, str]] = []
    current_speaker: str | None = None
    current_parts: list[str] = []

    def flush() -> None:
        if current_speaker is not None and current_parts:
            parsed.append((current_speaker, " ".join(current_parts).strip()))

    for line in lines:
        match = _TURN_RE.match(line.strip())
        if match:
            flush()
            current_speaker = _normalise_speaker(match.group(1))
            current_parts = [match.group(2).strip()]
        elif current_speaker is None:
            current_speaker = "caller"
            current_parts = [line.strip()]
        else:
            current_parts.append(line.strip())
    flush()

    rendered_parts: list[str] = []
    turns: list[Turn] = []
    cursor = 0
    for speaker, text in parsed:
        rendered = f"{speaker.upper()}: {text}"
        start = cursor
        end = start + len(rendered)
        turns.append(Turn(speaker=speaker, text=text, start=start, end=end))
        rendered_parts.append(rendered)
        cursor = end + 1

    return Transcript(
        call_id=call_id,
        text="\n".join(rendered_parts),
        turns=turns,
        metadata=dict(metadata or {}),
    )


def transcript_from_record(record: dict[str, Any]) -> Transcript:
    call_id = str(record.get("call_id") or record.get("id") or "call-unknown")
    if "turns" in record:
        raw = "\n".join(
            f"{turn.get('speaker', 'caller')}: {turn.get('text', '')}" for turn in record["turns"]
        )
    else:
        raw = str(record.get("transcript") or record.get("text") or "")
    metadata = {
        key: value
        for key, value in record.items()
        if key not in {"call_id", "id", "turns", "transcript", "text", "labels"}
    }
    return parse_transcript(call_id, raw, metadata)


def load_jsonl(path: str | Path) -> list[Transcript]:
    transcripts: list[Transcript] = []
    with Path(path).open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON on line {line_number}: {exc}") from exc
            transcripts.append(transcript_from_record(record))
    return transcripts


def ingest_records(records: Iterable[dict[str, Any]]) -> list[Transcript]:
    return [transcript_from_record(record) for record in records]
