"""Reproducible retrieval benchmark: correctness, cost and latency per provider.

Providers are local retrievers (keyword, TF-IDF, hybrid) standing in for vendor
APIs, so the whole benchmark runs offline with no API keys. Every cell keeps an
audit record: request, response, judge verdict, latency and estimated cost.
"""
import json
import math
import re
import time
from collections import Counter

DOCS = [
    ("kafka", "Apache Kafka streams events through partitioned topics with consumer groups and exactly once semantics"),
    ("spark", "Apache Spark processes large datasets with distributed transformations and structured streaming"),
    ("airflow", "Apache Airflow schedules data pipelines as directed acyclic graphs of tasks with retries"),
    ("delta", "Delta Lake adds ACID transactions time travel and schema enforcement to data lake tables"),
    ("rag", "Retrieval augmented generation grounds language model answers in retrieved documents with citations"),
    ("agents", "LangGraph agents plan work call tools keep checkpoints and pause for human approval gates"),
    ("evals", "Evaluation harnesses score model outputs against labelled tasks with refusal tests and rubrics"),
    ("fraud", "Fraud detection rules flag velocity anomalies structuring and sanctions hits for analyst review"),
    ("kyb", "Know your business verification checks company registry records owners and watchlists before onboarding"),
    ("robotics", "Robot demonstration episodes record camera frames joint actions and tactile force for imitation learning"),
]

# 30 hand-labelled tasks: (query, expected doc id). Frozen ground truth.
TASKS = [
    ("streaming events partitioned topics consumer groups", "kafka"),
    ("exactly once event streaming", "kafka"),
    ("kafka consumer lag partitions", "kafka"),
    ("distributed transformations large datasets", "spark"),
    ("structured streaming spark jobs", "spark"),
    ("spark shuffle partitions performance", "spark"),
    ("schedule pipelines dag tasks retries", "airflow"),
    ("airflow operators sensors scheduling", "airflow"),
    ("pipeline orchestration dependencies", "airflow"),
    ("acid transactions data lake time travel", "delta"),
    ("schema enforcement delta tables", "delta"),
    ("lakehouse versioned tables", "delta"),
    ("grounded answers retrieved documents citations", "rag"),
    ("hybrid retrieval bm25 dense embeddings", "rag"),
    ("rag refusal when answer not found", "rag"),
    ("agents plan call tools approval", "agents"),
    ("langgraph checkpoints planner worker", "agents"),
    ("multi agent workflow budgets gates", "agents"),
    ("labelled tasks scoring model outputs", "evals"),
    ("eval harness refusal tests rubric", "evals"),
    ("benchmark correctness cost latency", "evals"),
    ("fraud velocity anomalies sanctions", "fraud"),
    ("transaction monitoring structuring alerts", "fraud"),
    ("fraud rules analyst review queue", "fraud"),
    ("business verification registry owners watchlist", "kyb"),
    ("kyb onboarding company checks", "kyb"),
    ("merchant verification beneficial owner", "kyb"),
    ("robot episodes camera joint tactile", "robotics"),
    ("imitation learning demonstration data", "robotics"),
    ("tactile force robot manipulation dataset", "robotics"),
]

TOKEN = re.compile(r"[a-z]+")


def tokens(text):
    return TOKEN.findall(text.lower())


def keyword_rank(query, docs=DOCS):
    q = Counter(tokens(query))
    scored = [(sum(min(q[t], Counter(tokens(d))[t]) for t in q), doc_id) for doc_id, d in docs]
    return [doc_id for _, doc_id in sorted(scored, reverse=True)]


def tfidf_rank(query, docs=DOCS):
    doc_tokens = [(doc_id, Counter(tokens(d))) for doc_id, d in docs]
    df = Counter()
    for _, counts in doc_tokens:
        df.update(counts.keys())
    n = len(docs)

    def vec(counts):
        return {t: c * math.log((n + 1) / (df[t] + 1)) for t, c in counts.items()}

    qv = vec(Counter(tokens(query)))
    scored = []
    for doc_id, counts in doc_tokens:
        dv = vec(counts)
        dot = sum(qv[t] * dv.get(t, 0) for t in qv)
        norm = math.sqrt(sum(v * v for v in qv.values())) * math.sqrt(sum(v * v for v in dv.values()))
        scored.append((dot / norm if norm else 0.0, doc_id))
    return [doc_id for _, doc_id in sorted(scored, reverse=True)]


def hybrid_rank(query, docs=DOCS):
    kw = keyword_rank(query, docs)
    tf = tfidf_rank(query, docs)
    score = Counter()
    for rank, doc_id in enumerate(kw):
        score[doc_id] += 1 / (60 + rank)
    for rank, doc_id in enumerate(tf):
        score[doc_id] += 1 / (60 + rank)
    return [doc_id for doc_id, _ in score.most_common()]


PROVIDERS = {"keyword": keyword_rank, "tfidf": tfidf_rank, "hybrid": hybrid_rank}
# Estimated cost per query in USD, standing in for vendor pricing.
COST_PER_QUERY = {"keyword": 0.0001, "tfidf": 0.0002, "hybrid": 0.0003}


def run_benchmark(tasks=TASKS):
    """Return (leaderboard rows, audit records). Judge = exact ground-truth match."""
    audit = []
    rows = []
    for name, ranker in PROVIDERS.items():
        correct_at_1 = correct_at_3 = 0
        latencies = []
        for query, expected in tasks:
            start = time.perf_counter()
            ranking = ranker(query)
            latency_ms = (time.perf_counter() - start) * 1000
            latencies.append(latency_ms)
            hit1 = ranking[0] == expected
            hit3 = expected in ranking[:3]
            correct_at_1 += hit1
            correct_at_3 += hit3
            audit.append({
                "provider": name, "query": query, "expected": expected,
                "response_top3": ranking[:3], "judge": "correct" if hit1 else "incorrect",
                "latency_ms": round(latency_ms, 3), "cost_usd": COST_PER_QUERY[name],
            })
        rows.append({
            "provider": name,
            "precision_at_1": round(correct_at_1 / len(tasks), 3),
            "precision_at_3": round(correct_at_3 / len(tasks), 3),
            "median_latency_ms": round(sorted(latencies)[len(latencies) // 2], 3),
            "total_cost_usd": round(COST_PER_QUERY[name] * len(tasks), 4),
            "tasks": len(tasks),
        })
    return rows, audit


def drift_check(previous_audit, current_audit):
    """Compare two audit trails cell by cell; return changed cells."""
    prev = {(r["provider"], r["query"]): r["judge"] for r in previous_audit}
    return [
        {"provider": r["provider"], "query": r["query"], "was": prev.get((r["provider"], r["query"])), "now": r["judge"]}
        for r in current_audit
        if prev.get((r["provider"], r["query"])) not in (None, r["judge"])
    ]


def leaderboard_markdown(rows):
    lines = ["| Provider | Precision@1 | Precision@3 | Median latency (ms) | Total cost (USD) |",
             "| --- | --- | --- | --- | --- |"]
    for r in sorted(rows, key=lambda x: -x["precision_at_1"]):
        lines.append(f"| {r['provider']} | {r['precision_at_1']} | {r['precision_at_3']} | "
                     f"{r['median_latency_ms']} | {r['total_cost_usd']} |")
    return "\n".join(lines) + "\n"
