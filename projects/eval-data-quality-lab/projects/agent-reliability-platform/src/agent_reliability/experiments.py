"""Experiment loop: ship a bet, measure it, kill or automate it.

Each experiment declares a hypothesis, a success metric threshold and
a budget. The loop records outcomes and promotes only experiments that
clear the threshold with enough samples; the rest are killed with the
evidence attached, so growth work compounds instead of accumulating.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Experiment:
    name: str
    hypothesis: str
    threshold: float          # minimum conversion rate to promote
    min_samples: int = 30
    sent: int = 0
    converted: int = 0
    status: str = "running"   # running | promoted | killed

    @property
    def rate(self) -> float:
        return self.converted / self.sent if self.sent else 0.0

    def record(self, sent: int, converted: int) -> str:
        self.sent += sent
        self.converted += converted
        if self.sent >= self.min_samples:
            self.status = "promoted" if self.rate >= self.threshold else "killed"
        return self.status


@dataclass
class ExperimentLoop:
    experiments: list[Experiment] = field(default_factory=list)

    def add(self, exp: Experiment) -> Experiment:
        self.experiments.append(exp)
        return exp

    def report(self) -> dict:
        return {
            e.name: {"status": e.status, "rate": round(e.rate, 4),
                     "sent": e.sent, "converted": e.converted}
            for e in self.experiments
        }
