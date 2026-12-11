# DocPilot

[![CI](https://github.com/sidmahata/docpilot/actions/workflows/ci.yml/badge.svg)](https://github.com/sidmahata/docpilot/actions/workflows/ci.yml)

A docs assistant built from scratch with retrieval-augmented generation (RAG). Ask a question about the [Laravel documentation](https://github.com/laravel/docs) and get a short answer that cites the exact sections it came from, or "I don't know" when the docs don't cover it.

No RAG framework: chunking, embedding, storage, hybrid search and prompting are all plain Python and SQL, so every step can be explained and measured.

```
$ docpilot ask "how do I filter posts by whether they have comments matching a condition?"
You may use the `whereHas` method to define additional query constraints on your `has` queries. [...] [1]

Sources:
[1] eloquent-relationships#querying-relationship-existence
...
```

## How it works

```
Indexing (offline)
  Laravel docs (.md) ─► split by heading ─► embed (nomic-embed-text) ─► Postgres: text + vector + full-text index

Answering
  question ─► embed ─┬─► vector search  (pgvector, cosine) ─ top 20 ─┐
                     └─► keyword search (Postgres full-text) top 20 ─┴─► merge (reciprocal rank fusion) ─► top 5
             ─► nothing close enough and no keyword hit?  ─► "I don't know" (the LLM is never called)
             ─► otherwise: numbered sources + rules ─► LLM ─► answer with [n] citations
```

- **Chunking by heading.** Each `##`–`####` section is one chunk and keeps its heading path and anchor, so every answer links back to a real section. The page title and heading path are embedded with the text, so a short section still carries its context.
- **Incremental ingest.** Each chunk stores a SHA-256 of the exact text that was embedded; re-running ingest only re-embeds sections that changed. 4,082 sections, upserted on `(doc, anchor)`.
- **Hybrid search.** Vector search is good at meaning and bad at exact names: for `whereHas` it returned unrelated `assert…Has` methods. Full-text search catches exact names but misses paraphrases. Both run and are merged with reciprocal rank fusion, which uses only ranks, so a cosine distance never has to be compared with a text-search score. For the `whereHas` question, the right section went from outside the top 5 to #1.
- **Grounded answers.** The system prompt requires answering only from the numbered sources, citing them, and treating sources as data rather than instructions. A relevance gate refuses before calling the LLM, and a code check removes a refusal sentence that a small model sometimes appends to a real answer.

## Evaluation

`eval/questions.jsonl` holds 20 questions, each with the doc sections a Laravel developer would accept as the answer, chosen by reading the docs rather than from search output. They are tagged `exact` (a method name in the question), `paraphrase` (meaning only) and `howto`. The retrieval eval needs no LLM:

- **hit@5**: is an accepted section in the top 5?
- **MRR**: 1 / the position of the first accepted section, averaged (#1 → 1.0, #2 → 0.5, missing → 0)

```
uv run docpilot eval eval/questions.jsonl
```

|            | n  | vector hit@5 | vector MRR | hybrid hit@5 | hybrid MRR |
|------------|----|--------------|------------|--------------|------------|
| all        | 20 | 0.75         | 0.69       | **0.80**     | **0.70**   |
| exact      | 7  | 0.86         | 0.79       | **1.00**     | **0.93**   |
| howto      | 6  | **1.00**     | **1.00**   | 0.83         | 0.75       |
| paraphrase | 7  | 0.43         | 0.33       | **0.57**     | **0.43**   |

What the eval changed:

- **The first hybrid version didn't help** (hit@5 0.75 vs 0.75). Keyword search ORed every word, so for "How do I use whereHas?" the common word "use" flooded the keyword results. It now tries all words (AND) first and falls back to OR only when that finds nothing, which took exact-name questions from 0.86 to 1.00.
- **Vector search still wins on plain how-to questions**, where broad keyword matches ("send", "email") pull in near-miss sections.
- **Paraphrases are the open problem.** "A link that stops working after a few minutes" shares no words with "temporary URLs", and the embedding doesn't bridge the gap. A reranker or query rewriting is the next step; more keyword tuning on 20 questions would only overfit them.

## GitHub issue bot (event-driven)

Open an issue with the **Ask the docs** template (it adds the `question` label) and DocPilot replies with a cited answer, or labels the issue `needs-human` when retrieval isn't confident. Examples: [a cited answer](https://github.com/sidmahata/docpilot/issues/1), [another](https://github.com/sidmahata/docpilot/issues/2), and [an off-topic question routed to a human](https://github.com/sidmahata/docpilot/issues/3) (labelled `needs-human`, no answer guessed).

```
issue opened ─► GitHub webhook (HMAC-signed) ─► FastAPI /webhooks/github ─► jobs table ─► 202 Accepted
                                                                               │
                         worker: claim (FOR UPDATE SKIP LOCKED) ─► ask() ─► comment with links
                                                                         └─► or label "needs-human"
```

- **Signature first:** HMAC-SHA256 of the raw body, compared in constant time; with no secret configured, every request is rejected.
- **Acknowledge fast, work later:** the route only stores the job and returns 202, because GitHub stops waiting after 10 seconds and a local LLM answer takes longer.
- **Idempotent:** GitHub's delivery ID is unique in the jobs table, so a redelivered webhook can't produce a second answer.
- **Postgres as the queue:** `FOR UPDATE SKIP LOCKED` lets several workers run without taking the same job; a partial index keeps the pending lookup small.
- **Retries:** a failed job goes back to `pending` up to 3 attempts, then `failed`, with the last error stored.

Run it locally (webhooks reach the laptop through [smee.io](https://smee.io)):

```bash
# .env: GITHUB_REPO, GITHUB_TOKEN (fine-grained, Issues: read and write), DOCPILOT_WEBHOOK_SECRET
uv run uvicorn docpilot.webhook:app --port 8010
uv run docpilot worker
npx smee-client --url https://smee.io/<channel> --target http://localhost:8010/webhooks/github
```

Then add a webhook in the repo settings: payload URL = the smee channel, content type `application/json`, the same secret, event **Issues**.

Not done yet: backoff between retries and not retrying 4xx errors, a timeout that frees jobs stuck in `running` after a crash, and `LISTEN/NOTIFY` instead of polling.

## Stack

Python 3.12 · PostgreSQL 17 + pgvector (HNSW, GIN) · psycopg 3 · Ollama (`nomic-embed-text` embeddings, `llama3.1` answers) · Anthropic (Claude) SDK, pointed at Ollama's Anthropic-compatible endpoint, so the provider is a config switch · FastAPI · Docker Compose · uv · ruff · pytest · GitHub Actions

## Run it

Needs Docker, [Ollama](https://ollama.com) and [uv](https://docs.astral.sh/uv/).

```bash
docker compose up -d                       # Postgres + pgvector on localhost:5432
ollama pull nomic-embed-text && ollama pull llama3.1
cp .env.example .env                       # set DOCPILOT_MODEL=llama3.1
git clone --depth 1 https://github.com/laravel/docs ~/laravel-docs

uv run docpilot ingest ~/laravel-docs      # chunk, embed and store (re-runs only embed changes)
uv run docpilot search "how do I eager load a relationship?"
uv run docpilot ask "what is a facade?"

uv run pytest                              # 25 tests; no database, Ollama or GitHub needed
```

## Status

| | |
|---|---|
| Done | heading-based chunking, embedding, incremental ingest, vector search, hybrid search (RRF), cited answers with an "I don't know" gate, retrieval eval (hit@5 and MRR, vector vs hybrid), tests and CI, event-driven GitHub issue bot |
| Next | retry backoff and stuck-job timeout for the bot, a reranker for paraphrased questions |

## Known limits

- Ollama silently truncates input past the embedding model's 2,048-token context; 9 very long sections (the longest is 11,036 characters) are only partly embedded.
- Headings that repeat within a page get a numeric suffix on their anchor, which doesn't match Laravel's site for those few sections.
- Sections deleted from the docs are not yet removed from the index.
- The local 8B model follows the length and per-claim citation rules loosely.
