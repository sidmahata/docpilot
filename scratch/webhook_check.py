"""Send a fake, correctly signed "issue opened" webhook to the local server, like GitHub would."""

import hashlib
import hmac
import json
import uuid

import httpx

from docpilot.config import load_settings

URL = "http://localhost:8010/webhooks/github"

payload = {
    "action": "opened",
    "issue": {
        "number": 1,
        "title": "How do I use whereHas?",
        "body": "I want posts that have at least one approved comment.",
        "labels": [{"name": "question"}],
    },
}

body = json.dumps(payload).encode()  # sign and send exactly these bytes
secret = load_settings().webhook_secret
signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
delivery = str(uuid.uuid4())

headers = {
    "Content-Type": "application/json",
    "X-GitHub-Event": "issues",
    "X-GitHub-Delivery": delivery,
    "X-Hub-Signature-256": signature,
}

first = httpx.post(URL, content=body, headers=headers)
print("first: ", first.status_code, first.json())

again = httpx.post(URL, content=body, headers=headers)  # same delivery ID, as in a GitHub redelivery
print("again: ", again.status_code, again.json())

tampered = httpx.post(URL, content=body + b" ", headers=headers)  # body changed after signing
print("tampered:", tampered.status_code, tampered.json())
