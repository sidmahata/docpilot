# Learning log

What I learned in each phase, what surprised me, and what I'd do differently. Interview talking points at the end of each phase.

---

## Phase 0 — Setup, Python warm-up and fundamentals

### Tooling (19–20 Nov 2026)
- Installed `uv` with the official installer: Homebrew builds it from source on macOS 14, which is too slow.
- Docker runs on OrbStack. A stale, unverified Docker Hub login blocked image pulls until `docker logout`.
- The API key is delayed by a card payment issue, so I test against a **local model with Ollama** (`llama3.2:3b`, about 2 GB, on an M1 with 16 GB RAM). Before installing, I had to free disk space: only 2.1 GB was left.
- Ollama accepts Anthropic-style requests at `http://localhost:11434/v1/messages`, so the official `anthropic` SDK works against it. Switching to Claude later means changing only the base URL, the API key and the model name.

### Dependencies with `uv` (21 Nov 2026)
- `uv add anthropic python-dotenv` changes three things:
  - `pyproject.toml` — my **direct** dependencies, with a minimum version (`anthropic>=2.12.0`). What is *allowed*.
  - `uv.lock` — the exact version and checksum of **every** package, including transitive ones such as `pydantic` and `httpx`. What was *chosen*.
  - `.venv` — the project's own environment, used by `uv run`.
- The **resolver** in `uv` finds a set of versions that work together; the lockfile records the result so everyone gets the same set. `uv sync` makes `.venv` match the lockfile exactly, removing anything extra.
- Commit `pyproject.toml` and `uv.lock` together.

### First API call (21–22 Nov 2026)
Script: `scratch/first_call.py`, against `llama3.2:3b` through Ollama.

- **The client** holds connection settings (`base_url`, `api_key`) and is reused. Ollama ignores the key, but the SDK requires one.
- **A request** needs `model`, `max_tokens` (a cap on the *output*, not the input) and `messages` (a list of `{role, content}` turns, starting with `user`). `system` is a separate parameter, not a message.
- **The response** is a typed pydantic object (`anthropic.types.message.Message`), so fields are attributes: `response.usage`, not `response["usage"]`.
- **`content` is a list of blocks**, not a string. A reply can mix text, thinking and tool calls. Don't assume `content[0]` is text: on Claude Haiku 5.5, thinking is on by default and the first block may be a thinking block. Loop and check `block.type == "text"`.

**Experiments**
1. `max_tokens=5` → the answer was cut off mid-sentence and `stop_reason` was `max_tokens`. A truncated answer looks normal unless you check `stop_reason`.
2. A long, multi-part question with `max_tokens=200` → also cut off. Its usage (`input_tokens=25`, `cache_read_input_tokens=35`) looked too small for the prompt, which led to experiment 5.
3. `system="You are a PHD scholar."` made the answer more formal, but "Who are you?" still answered "Llama". A system prompt shapes behaviour; it doesn't replace what the model learned in training.
4. The same prompt run twice gave different answers. That's **sampling**: the model scores every possible next token and picks one at random according to those probabilities (Ollama's default temperature is about 0.8).
5. **Cache test:**

   | Run | `input_tokens` | `cache_read_input_tokens` | Total |
   |---|---|---|---|
   | After `ollama stop llama3.2:3b` (cold) | 43 | 0 | 43 |
   | Same script again (warm) | 1 | 42 | 43 |

   - I first assumed (and so did Claude) that Ollama's `cache_read_input_tokens` *overlaps* `input_tokens`. The test showed they **add up**: `input_tokens` is the part processed fresh, `cache_read_input_tokens` the part reused. Same meaning as Anthropic's API.
   - The prompt is bigger than what I typed: Llama's chat template adds special tokens and its own system text.
   - 42 and not 43: the last prompt token always runs fresh to produce the first output token.
   - Ollama's cache is the model's **KV cache** kept in memory from the last request: automatic, free, only faster. Anthropic's **prompt caching** is opt-in (`cache_control`), needs a minimum prompt length, and is billed differently (reads ~0.1× input price, writes ~1.25×).

**What I'd do differently:** test an assumption about API numbers with a small experiment before building on it. The cost tracker would have under-counted Ollama tokens.

**Consequences for the code**
- The `CostTracker` keeps uncached input, cache reads, cache writes and output as separate buckets, each with its own price, and adds them for totals.
- Always check `stop_reason`; surface `max_tokens` as a warning.
- Evals must check meaning, not exact strings, and run each case more than once. On Claude, `temperature` is being removed, so outputs can't be made deterministic.

### Interview talking points
- **What is a token?** The unit a model reads and writes: a word, part of a word or a character, mapped to an integer id. Pricing, context limits and `max_tokens` are all counted in tokens.
- **Why is the API stateless?** Each request carries the whole conversation; the server keeps nothing between calls. Longer chats cost more per turn, which is why caching and context management matter.
- **Input vs output pricing.** Output tokens cost several times more than input (Claude: 5×), because each one is generated in sequence; input is processed in parallel.
- **What does prompt caching save?** Re-processing a repeated prompt prefix. Put stable content (system prompt, tools, documents) first; prove it works with `cache_read_input_tokens`.
- **Why does the same prompt give different answers?** Sampling from a probability distribution. Consequence: evals compare meaning and run cases several times.
- **What does `stop_reason` tell you?** Why generation stopped: `end_turn` (finished), `max_tokens` (truncated), `tool_use` (wants a tool), `refusal`, and others. Always check it before trusting the content.
- **What does a system prompt do?** Sets role, tone and rules for the whole conversation. It steers behaviour but doesn't change the model's knowledge.
- **`pyproject.toml` vs lockfile.** Allowed version ranges vs the exact resolved set, for reproducible installs.
