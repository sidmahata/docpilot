"""Receive GitHub webhooks: check the signature, queue the question, reply at once.

The slow part (search + LLM) happens later in the worker. GitHub gives up on a
webhook after 10 seconds, and a local LLM answer can take longer than that.
"""

import json

from fastapi import FastAPI, Header, HTTPException, Request

from docpilot.config import load_settings
from docpilot.db import connect
from docpilot.jobs import enqueue
from docpilot.signature import verify_signature

QUESTION_LABEL = "question"

app = FastAPI(title="DocPilot webhook")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/webhooks/github", status_code=202)
async def github_webhook(
    request: Request,
    x_github_event: str = Header(),
    x_github_delivery: str = Header(),
    x_hub_signature_256: str = Header(default=""),
) -> dict[str, str]:
    settings = load_settings()
    # The raw bytes: the signature is computed over exactly these.
    body = await request.body()

    if not verify_signature(settings.webhook_secret, body, x_hub_signature_256):
        raise HTTPException(status_code=401, detail="bad signature")

    if x_github_event == "ping":  # GitHub sends this once when the webhook is created
        return {"status": "pong"}
    if x_github_event != "issues":
        return {"status": "ignored", "reason": f"event {x_github_event}"}

    payload = json.loads(body)
    issue = payload["issue"]
    labels = {label["name"] for label in issue["labels"]}
    if payload["action"] != "opened" or QUESTION_LABEL not in labels:
        return {"status": "ignored", "reason": "not a new question issue"}

    question = f"{issue['title']}\n\n{issue.get('body') or ''}".strip()

    # A short blocking insert inside an async route: fine at this volume.
    with connect(settings.database_url) as conn:
        created = enqueue(conn, x_github_delivery, issue["number"], question)

    return {"status": "queued" if created else "duplicate"}
