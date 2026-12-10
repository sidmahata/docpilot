from dataclasses import dataclass

import psycopg

from docpilot.chunker import Chunk
from docpilot.embed import embed, query_text


@dataclass(frozen=True)
class SearchResult:
    chunk: Chunk
    distance: float


SEARCH_SQL = """
    SELECT doc, title, heading_path, anchor, content, embedding <=> %s::vector AS distance
    FROM chunks
    ORDER BY distance
    LIMIT %s
"""


def search(conn: psycopg.Connection, question: str, k: int = 5) -> list[SearchResult]:
    query_vector = embed([query_text(question)])[0]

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
        for doc, title, heading_path, anchor, content, distance in conn.execute(
            SEARCH_SQL, (query_vector, k)
        )
    ]

    return results
