"""Hybrid retrieval over policy clauses: BM25 plus TF-IDF, fused by rank."""

from __future__ import annotations

import math
import re
from collections import Counter

from .policy import Clause

TOKEN = re.compile(r"[a-z0-9]+")


def tokens(text: str) -> list[str]:
    return TOKEN.findall(text.lower())


class ClauseIndex:
    def __init__(self, clauses: list[Clause]):
        self.clauses = clauses
        self.doc_tokens = [tokens(c.text) for c in clauses]
        self.doc_counts = [Counter(t) for t in self.doc_tokens]
        self.avg_len = (
            sum(len(t) for t in self.doc_tokens) / len(self.doc_tokens)
            if self.doc_tokens else 0.0
        )
        df: Counter = Counter()
        for counts in self.doc_counts:
            df.update(counts.keys())
        n = max(len(clauses), 1)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    def _bm25(self, query: str) -> list[float]:
        scores = []
        for counts, doc in zip(self.doc_counts, self.doc_tokens):
            score = 0.0
            for term in tokens(query):
                tf = counts.get(term, 0)
                if not tf:
                    continue
                denom = tf + 1.5 * (1 - 0.75 + 0.75 * len(doc) / max(self.avg_len, 1))
                score += self.idf.get(term, 0.0) * (tf * 2.5) / denom
            scores.append(score)
        return scores

    def _tfidf(self, query: str) -> list[float]:
        q_counts = Counter(tokens(query))
        q_vec = {t: c * self.idf.get(t, 0.0) for t, c in q_counts.items()}
        q_norm = math.sqrt(sum(v * v for v in q_vec.values()))
        scores = []
        for counts in self.doc_counts:
            d_vec = {t: c * self.idf.get(t, 0.0) for t, c in counts.items()}
            d_norm = math.sqrt(sum(v * v for v in d_vec.values()))
            dot = sum(q_vec[t] * d_vec.get(t, 0.0) for t in q_vec)
            scores.append(dot / (q_norm * d_norm) if q_norm and d_norm else 0.0)
        return scores

    @staticmethod
    def _ranks(scores: list[float]) -> dict[int, int]:
        order = sorted(range(len(scores)), key=lambda i: -scores[i])
        return {doc: rank for rank, doc in enumerate(order)}

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        if not self.clauses:
            return []
        bm25 = self._bm25(query)
        tfidf = self._tfidf(query)
        bm25_rank = self._ranks(bm25)
        tfidf_rank = self._ranks(tfidf)
        fused = [
            (1 / (60 + bm25_rank[i]) + 1 / (60 + tfidf_rank[i]), i)
            for i in range(len(self.clauses))
        ]
        results = []
        for score, i in sorted(fused, reverse=True)[:top_k]:
            clause = self.clauses[i]
            results.append({
                "clause_id": clause.clause_id,
                "kind": clause.kind,
                "text": clause.text,
                "score": round(score, 6),
                "bm25": round(bm25[i], 4),
                "tfidf": round(tfidf[i], 4),
            })
        return results
