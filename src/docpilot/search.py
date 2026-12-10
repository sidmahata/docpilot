from dataclasses import dataclass

import psycopg

from docpilot.chunker import Chunk
from docpilot.embed import embed, query_text


@dataclass(frozen=True)
class SearchResult:
    chunk: Chunk
    distance: float


VECTOR_SQL = """
    SELECT doc, title, heading_path, anchor, content, embedding <=> %s::vector AS distance
    FROM chunks
    ORDER BY distance
    LIMIT %s
"""

KEYWORD_SQL = """
    SELECT doc, title, heading_path, anchor, content,
        embedding <=> %s::vector AS distance
    FROM chunks,
        CAST(replace(plainto_tsquery('english', %s)::text, '&', '|') AS tsquery) AS q
    WHERE tsv @@ q
    ORDER BY ts_rank_cd(tsv, q) DESC
    LIMIT %s
"""

KEYWORD_AND_SQL = """
    SELECT doc, title, heading_path, anchor, content,
        embedding <=> %s::vector AS distance
    FROM chunks,
        websearch_to_tsquery('english', %s) AS q
    WHERE tsv @@ q
    ORDER BY ts_rank_cd(tsv, q) DESC
    LIMIT %s
"""


def to_results(rows) -> list[SearchResult]:
    results = [
        SearchResult(
            Chunk(
                doc=doc,
                title=title,
                heading_path=tuple(heading_path),
                anchor=anchor,
                content=content,
            ),
            distance,
        )
        for doc, title, heading_path, anchor, content, distance in rows
    ]

    return results


def vector_search(
    conn: psycopg.Connection, query_vector: list[float], k: int = 5
) -> list[SearchResult]:
    return to_results(conn.execute(VECTOR_SQL, (query_vector, k)))


def keyword_search(
    conn: psycopg.Connection, question: str, query_vector: list[float], k: int = 5
) -> list[SearchResult]:
    and_results = to_results(conn.execute(KEYWORD_AND_SQL, (query_vector, question, k)))
    if len(and_results) > 0:
        return and_results
    return to_results(conn.execute(KEYWORD_SQL, (query_vector, question, k)))


def search(conn: psycopg.Connection, question: str, k: int = 5) -> list[SearchResult]:
    query_vector = embed([query_text(question)])[0]
    return vector_search(conn=conn, query_vector=query_vector, k=k)


def rrf(rankings: list[list[SearchResult]], k: int = 60) -> list[SearchResult]:
    scores: dict[tuple[str, str], float] = {}
    by_key: dict[tuple[str, str], SearchResult] = {}
    for search_list in rankings:
        for rank, result in enumerate(search_list, start=1):
            key = (result.chunk.doc, result.chunk.anchor)
            scores[key] = scores.get(key, 0) + 1 / (k + rank)
            by_key[key] = result

    ordered_keys = sorted(scores, key=scores.get, reverse=True)
    return [by_key[key] for key in ordered_keys]


def hybrid_search(
    conn: psycopg.Connection, question: str, k: int = 5, candidates: int = 20
) -> tuple[list[SearchResult], bool]:
    query_vector = embed([query_text(question)])[0]
    vector_results = vector_search(conn=conn, query_vector=query_vector, k=candidates)
    keyword_results = keyword_search(
        conn=conn, question=question, query_vector=query_vector, k=candidates
    )
    merged = rrf([vector_results, keyword_results])

    return merged[:k], len(keyword_results) > 0
