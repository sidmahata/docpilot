# DocPilot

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

## Stack

Python 3.12 · PostgreSQL 17 + pgvector (HNSW, GIN) · psycopg 3 · Ollama (`nomic-embed-text` embeddings, `llama3.1` answers) · Anthropic (Claude) SDK, pointed at Ollama's Anthropic-compatible endpoint, so the provider is a config switch · Docker Compose · uv · ruff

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
```

## Status

| | |
|---|---|
| Done | heading-based chunking, embedding, incremental ingest, vector search, hybrid search (RRF), cited answers with an "I don't know" gate |
| In progress | retrieval evaluation (hit rate@5 and MRR, vector vs hybrid), event-driven GitHub issue bot, tests and CI |

## Known limits

- Ollama silently truncates input past the embedding model's 2,048-token context; 9 very long sections (the longest is 11,036 characters) are only partly embedded.
- Headings that repeat within a page get a numeric suffix on their anchor, which doesn't match Laravel's site for those few sections.
- Sections deleted from the docs are not yet removed from the index.
- The local 8B model follows the length and per-claim citation rules loosely.
