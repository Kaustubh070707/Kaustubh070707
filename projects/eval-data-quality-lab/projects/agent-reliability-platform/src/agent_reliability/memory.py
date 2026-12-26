"""Grounded user-memory graph with contradiction and staleness checks.

Facts are stored as (subject, predicate, value) triples with a source
turn and timestamp. Recall returns only facts with evidence; a newer
fact for the same predicate supersedes the old one instead of both
being served, and stale facts are flagged rather than silently used.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Fact:
    subject: str
    predicate: str
    value: str
    source_turn: int
    ts: float
    superseded: bool = False


class MemoryGraph:
    def __init__(self, stale_after: float = 90 * 24 * 3600):
        self.facts: list[Fact] = []
        self.stale_after = stale_after

    def remember(self, subject: str, predicate: str, value: str,
                 source_turn: int, ts: float) -> Fact:
        for f in self.facts:
            if (f.subject, f.predicate) == (subject, predicate) and not f.superseded:
                if f.value == value:
                    return f  # duplicate write is a no-op
                f.superseded = True  # contradiction: newest wins, old kept for audit
        fact = Fact(subject, predicate, value, source_turn, ts)
        self.facts.append(fact)
        return fact

    def recall(self, subject: str, now: float) -> list[dict]:
        out = []
        for f in self.facts:
            if f.subject != subject or f.superseded:
                continue
            out.append({
                "predicate": f.predicate,
                "value": f.value,
                "source_turn": f.source_turn,
                "stale": (now - f.ts) > self.stale_after,
            })
        return out

    def audit_trail(self, subject: str, predicate: str) -> list[Fact]:
        return [f for f in self.facts
                if (f.subject, f.predicate) == (subject, predicate)]
