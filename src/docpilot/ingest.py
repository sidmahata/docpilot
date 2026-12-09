from collections import Counter
from itertools import batched
from pathlib import Path

import psycopg

from docpilot.chunker import iter_chunks
from docpilot.embed import document_text, embed, hash_text

UPSERT_SQL = """
    INSERT INTO chunks (doc, title, heading_path, anchor, content, content_hash, embedding, tsv)
    VALUES (%s, %s, %s, %s, %s, %s, %s, to_tsvector('english', %s))
    ON CONFLICT (doc, anchor) DO UPDATE SET
        title = EXCLUDED.title,
        heading_path = EXCLUDED.heading_path,
        content = EXCLUDED.content,
        content_hash = EXCLUDED.content_hash,
        embedding = EXCLUDED.embedding,
        tsv = EXCLUDED.tsv
"""


def ingest(conn: psycopg.Connection, docs_dir: Path, batch_size: int = 32) -> int:
    conn.execute(Path(__file__).with_name("schema.sql").read_text())

    existing = {
        (doc, anchor): h
        for doc, anchor, h in conn.execute(
            "SELECT doc, anchor, content_hash FROM chunks"
        )
    }

    todo = []
    for chunk in iter_chunks(docs_dir):
        text = document_text(chunk)
        h = hash_text(text)
        if existing.get((chunk.doc, chunk.anchor)) != h:
            todo.append((chunk, text, h))

    counts = Counter((chunk.doc, chunk.anchor) for chunk, _, _ in todo)
    duplicates = [key for key, count in counts.items() if count > 1]
    if duplicates:
        raise ValueError(
            f"duplicate (doc, anchor) keys would overwrite each other: {duplicates}"
        )

    done = 0
    for batch in batched(todo, batch_size):
        vectors = embed([text for _, text, _ in batch])
        rows = []
        for (chunk, text, h), vector in zip(batch, vectors, strict=True):
            search_text = " ".join([chunk.title, *chunk.heading_path, chunk.content])
            rows.append(
                (
                    chunk.doc,
                    chunk.title,
                    list(chunk.heading_path),
                    chunk.anchor,
                    chunk.content,
                    h,
                    vector,
                    search_text,
                )
            )
        conn.cursor().executemany(UPSERT_SQL, rows)
        conn.commit()
        done += len(batch)
        print(f"{done}/{len(todo)}")
    return done
