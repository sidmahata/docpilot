"""Answer queued GitHub questions: claim a job, ask, post the result, mark it done.

Run one or several (`docpilot worker`); SKIP LOCKED in claim() keeps them from
taking the same job.
"""

import time

from docpilot.ask import IDK, ask
from docpilot.config import Settings
from docpilot.db import connect
from docpilot.github import add_label, format_comment, post_comment
from docpilot.jobs import claim, fail, finish
from docpilot.llm import make_client

NEEDS_HUMAN_LABEL = "needs-human"


def run_worker(settings: Settings, poll_seconds: float = 2.0) -> None:
    if not (settings.github_repo and settings.github_token):
        raise ValueError("GITHUB_REPO and GITHUB_TOKEN must be set to run the worker")

    client = make_client(settings)
    print(f"Worker started: answering questions on {settings.github_repo}")

    with connect(settings.database_url) as conn:
        while True:
            job = claim(conn)
            if job is None:  # queue is empty
                time.sleep(poll_seconds)
                continue

            job_id, issue_number, question = job
            try:
                answer = ask(conn, client, settings.model, question)
                if answer.text == IDK:
                    add_label(
                        settings.github_repo,
                        settings.github_token,
                        issue_number,
                        NEEDS_HUMAN_LABEL,
                    )
                    outcome = f"labelled {NEEDS_HUMAN_LABEL}"
                else:
                    post_comment(
                        settings.github_repo,
                        settings.github_token,
                        issue_number,
                        format_comment(answer),
                    )
                    outcome = "answered"
                finish(conn, job_id)
                print(f"job {job_id}: issue #{issue_number} {outcome}")
            # Any failure should be recorded and retried, not stop the worker.
            # Exception, not BaseException, so Ctrl+C still stops it.
            except Exception as e:  # noqa: BLE001
                conn.rollback()  # clear a failed transaction before recording the failure
                fail(conn, job_id, repr(e))
                print(f"job {job_id}: issue #{issue_number} failed: {e!r}")
