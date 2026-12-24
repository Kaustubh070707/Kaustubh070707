"""Run all three demos and write results to results/."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from lab.benchmark import leaderboard_markdown, run_benchmark
from lab.episode_qa import demo_episodes, run_qa
from lab.finance_ops import run_eval as finance_eval
from lab.kyb import run_eval

RESULTS = Path(__file__).parent / "results"


def main():
    RESULTS.mkdir(exist_ok=True)

    rows, audit = run_benchmark()
    (RESULTS / "leaderboard.md").write_text(leaderboard_markdown(rows))
    (RESULTS / "benchmark-audit.jsonl").write_text(
        "\n".join(json.dumps(r) for r in audit) + "\n")
    print("Benchmark leaderboard")
    print(leaderboard_markdown(rows))

    manifest = run_qa(demo_episodes())
    (RESULTS / "episode-qa-manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"Episode QA: {manifest['pass']} PASS, {manifest['review']} REVIEW, "
          f"{manifest['exclude']} EXCLUDE of {manifest['episodes']} episodes")

    kyb = run_eval()
    (RESULTS / "kyb-eval.json").write_text(json.dumps(kyb, indent=2))
    print(f"KYB eval: accuracy {kyb['accuracy']} on {kyb['cases']} cases, "
          f"false-approve rate {kyb['false_approve_rate']}")

    fin = finance_eval()
    (RESULTS / "finance-ops-eval.json").write_text(json.dumps(fin, indent=2))
    print(f"Finance-ops eval: accuracy {fin['accuracy']} on {fin['cases']} cases, "
          f"false-approve rate {fin['false_approve_rate']}, "
          f"agentic leverage {fin['agentic_leverage_accepted_per_review_minute']} accepted/review-minute")


if __name__ == "__main__":
    main()
