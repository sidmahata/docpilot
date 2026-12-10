"""Talk back to GitHub: comment on an issue, add a label.

Uses the REST API with a fine-grained token that can only write issues on one repo.
"""

import httpx

from docpilot.ask import Answer

API_URL = "https://api.github.com"
DOCS_BASE_URL = "https://laravel.com/docs/master"


def _headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def post_comment(repo: str, token: str, issue_number: int, body: str) -> None:
    httpx.post(
        f"{API_URL}/repos/{repo}/issues/{issue_number}/comments",
        headers=_headers(token),
        json={"body": body},
        timeout=30,
    ).raise_for_status()


def add_label(repo: str, token: str, issue_number: int, label: str) -> None:
    httpx.post(
        f"{API_URL}/repos/{repo}/issues/{issue_number}/labels",
        headers=_headers(token),
        json={"labels": [label]},
        timeout=30,
    ).raise_for_status()


def format_comment(answer: Answer) -> str:
    """The answer, then each source as a link to the real docs section."""
    lines = [answer.text, "", "**Sources**"]
    for n, result in enumerate(answer.sources, start=1):
        chunk = result.chunk
        path = " > ".join(chunk.heading_path)
        lines.append(f"{n}. [{chunk.title} > {path}]({chunk.url(DOCS_BASE_URL)})")
    lines += [
        "",
        "<sub>Answered automatically by DocPilot from the Laravel docs.</sub>",
    ]
    return "\n".join(lines)
