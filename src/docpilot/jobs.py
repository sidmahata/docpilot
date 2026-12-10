import psycopg

ENQUEUE_SQL = "INSERT INTO jobs (delivery_id, issue_number, question) VALUES (%s, %s, %s) ON CONFLICT (delivery_id) DO NOTHING RETURNING id"
CLAIM_SQL = """
UPDATE jobs
SET status = 'running', attempts = attempts + 1, updated_at = now()
WHERE id = (
    SELECT id FROM jobs
    WHERE status = 'pending'
    ORDER BY id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
RETURNING id, issue_number, question
"""
RETRY_SQL = """
UPDATE jobs
SET status = CASE WHEN attempts >= %s THEN 'failed' ELSE 'pending' END,
    last_error = %s,
    updated_at = now()
WHERE id = %s
"""
FINISH_SQL = """
UPDATE jobs SET status = 'done', updated_at = now() WHERE id = %s
"""


def enqueue(
    conn: psycopg.Connection, delivery_id: str, issue_number: int, question: str
) -> bool:
    row = conn.execute(ENQUEUE_SQL, (delivery_id, issue_number, question)).fetchone()
    conn.commit()

    return row is not None


def claim(conn: psycopg.Connection) -> tuple[int, int, str] | None:
    row = conn.execute(CLAIM_SQL).fetchone()
    conn.commit()
    return row


def fail(
    conn: psycopg.Connection, job_id: int, error: str, max_attempts: int = 3
) -> None:
    conn.execute(RETRY_SQL, (max_attempts, error, job_id))
    conn.commit()


def finish(conn: psycopg.Connection, job_id: int) -> None:
    conn.execute(FINISH_SQL, (job_id,))
    conn.commit()
