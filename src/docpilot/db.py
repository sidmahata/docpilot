"""Connection to Postgres with the pgvector extension."""

import psycopg
from pgvector.psycopg import register_vector


def connect(database_url: str) -> psycopg.Connection:
    """Open a connection that can send and receive `vector` values as Python lists."""
    conn = psycopg.connect(database_url)

    # The extension must exist before register_vector, which looks up the
    # `vector` type in this database. IF NOT EXISTS makes it safe on every run.
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    conn.commit()

    register_vector(conn)
    return conn
