"""Demo: failure mining, grounded memory, experiment loop, eval."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from agent_reliability import Experiment, ExperimentLoop, MemoryGraph, mine_failures
from agent_reliability.evalset import run_eval

DEMO = [
    {"role": "user", "text": "Can you renew my policy?"},
    {"role": "agent", "text": "The premium is 12000, guaranteed lowest."},
    {"role": "tool", "text": "error: CRM timeout"},
    {"role": "user", "text": "This is wrong, again?"},
]


def main() -> dict:
    report = mine_failures(DEMO)
    graph = MemoryGraph()
    graph.remember("user-1", "preferred_language", "Hindi", source_turn=3, ts=1000)
    graph.remember("user-1", "preferred_language", "English", source_turn=9, ts=2000)
    graph.remember("user-1", "city", "Pune", source_turn=4, ts=1000)
    loop = ExperimentLoop()
    loop.add(Experiment("handwritten-note", "personal note lifts replies", 0.10))
    loop.add(Experiment("generic-blast", "volume lifts replies", 0.10))
    loop.experiments[0].record(sent=50, converted=9)
    loop.experiments[1].record(sent=50, converted=2)
    return {
        "failure_report": report.to_dict(),
        "memory_recall": graph.recall("user-1", now=3000),
        "memory_audit": [f.__dict__ for f in graph.audit_trail("user-1", "preferred_language")],
        "experiments": loop.report(),
        "eval": run_eval(),
    }


if __name__ == "__main__":
    result = main()
    out = Path(__file__).parent / "results" / "demo_output.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
