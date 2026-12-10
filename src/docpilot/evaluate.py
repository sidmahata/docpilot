"""Retrieval eval: does the right doc section come back, and how high?"""

import json
from dataclasses import dataclass
from pathlib import Path

import psycopg

from docpilot.search import hybrid_search, search


def hit(found: list[str], expected: list[str]) -> float:
    if any(item in found for item in expected):
        return 1.0
    return 0.0


def reciprocal_rank(found: list[str], expected: list[str]) -> float:
    for position, key in enumerate(found, start=1):
        if key in expected:
            return 1 / position
    return 0.0


# --- Runner: everything below scores every question with each search method. ---

METHODS = ("vector", "hybrid")


@dataclass(frozen=True)
class Question:
    type: str
    question: str
    expected: list[str]


@dataclass(frozen=True)
class Score:
    question: Question
    method: str
    found: list[str]
    hit: float
    reciprocal_rank: float


def load_questions(path: Path) -> list[Question]:
    """One JSON object per line; blank lines are skipped."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [Question(**json.loads(line)) for line in lines if line.strip()]


def run_search(
    conn: psycopg.Connection, method: str, question: str, k: int
) -> list[str]:
    if method == "vector":
        results = search(conn, question, k=k)
    else:
        results, _ = hybrid_search(conn, question, k=k)
    return [f"{r.chunk.doc}#{r.chunk.anchor}" for r in results]


def run_eval(
    conn: psycopg.Connection, questions: list[Question], k: int = 5
) -> list[Score]:
    scores = []
    for q in questions:
        for method in METHODS:
            found = run_search(conn, method, q.question, k)
            scores.append(
                Score(
                    q,
                    method,
                    found,
                    hit(found, q.expected),
                    reciprocal_rank(found, q.expected),
                )
            )
    return scores


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def print_report(scores: list[Score], k: int) -> None:
    types = sorted({s.question.type for s in scores})
    print(
        f"{'':<12}{'n':>4}"
        + "".join(f"{m + ' hit@' + str(k):>14}{m + ' MRR':>12}" for m in METHODS)
    )
    for group in ["all", *types]:
        rows = [s for s in scores if group in ("all", s.question.type)]
        n = len(rows) // len(METHODS)
        cells = ""
        for m in METHODS:
            mine = [s for s in rows if s.method == m]
            cells += f"{mean([s.hit for s in mine]):>14.2f}{mean([s.reciprocal_rank for s in mine]):>12.2f}"
        print(f"{group:<12}{n:>4}{cells}")

    misses = [s for s in scores if s.hit == 0.0]
    if misses:
        print(f"\nMisses (expected section not in the top {k}):")
        for s in misses:
            top = s.found[0] if s.found else "-"
            print(
                f"  [{s.method}] {s.question.question}\n      expected {s.question.expected}, got #1 {top}"
            )
