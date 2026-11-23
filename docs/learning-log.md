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

### Settings from `.env` (22 Nov 2026)
Code: `src/docpilot/config.py` (`Settings` + `load_settings()`), used by `scratch/second_call.py`.

- **Why:** switch between Ollama and Claude by editing `.env`, not code; keep the API key out of git (`.env` is ignored, `.env.example` documents the settings and is committed).
- **Environment variables** are strings the shell passes to a process. `os.getenv(name, default)` returns a `str` or `None`; numbers must be converted. `load_dotenv()` copies `.env` into the environment.
- **Precedence:** `load_dotenv()` does not override variables already set. Tested: `DOCPILOT_MODEL=llama3.1` in the shell beat `llama3.2:3b` in `.env`. Real environments override local files on purpose.
- **`@dataclass(frozen=True)`** makes settings read-only after creation. The API key is deliberately not a field: the SDK reads `ANTHROPIC_API_KEY` itself, and secrets stay out of objects that might be printed or logged.
- **Fail fast:** validate every setting in one place at startup, with a message that names the setting. Checks added: provider in the allowed list, model set, API key set when the provider is `anthropic`, `DOCPILOT_MAX_TOKENS` an integer (`get_int_env`, which also treats an empty value as "use the default").
- **An error points at where something failed, not where it went wrong.** With the model check missing and `api_key=settings.model` by mistake, removing `DOCPILOT_MODEL` gave `api_key=None` → the SDK fell back to the empty `ANTHROPIC_API_KEY` → an *authentication* error. Two bugs together produced a misleading message; the startup check now gives `DOCPILOT_MODEL is not set`.
- **Without the key check,** the SDK only failed when the request was made ("Could not resolve authentication method"). `not os.getenv(...)` catches both a missing variable (`None`) and an empty one (`""`).
- **Exception chaining:** raising inside `except` prints both errors. `raise ... from None` hides the original when the new message says it all; `raise ... from err` keeps it when it adds context. Include the bad value in the message (`got 'abc'`).
- **Type hints are not enforced at runtime.** `max_tokens: str` held an `int` without complaint; mypy catches this. After `if not model: raise ...`, mypy narrows `str | None` to `str` (**type narrowing**).
- **`uvx` vs `uv run`:** `uvx mypy` runs in an isolated environment without the project's packages (`import-not-found`). Use `uv add --dev mypy` (a dev dependency group: tools for developing, not installed for users of the package) and `uv run mypy ...`.
- **Editable install:** `uv` installs the project itself into `.venv` in editable mode, so `from docpilot.config import ...` works from scratch scripts and code changes apply without reinstalling.

### Provider-neutral cost tracking (22–23 Nov 2026)
Code: `src/docpilot/costs.py` (`Usage`, `Price`, `PRICES`, `price_for`, `usage_from_messages_api`) and `src/docpilot/cost_tracker.py` (`Turn`, `CostTracker`); checked with `scratch/cost_check.py`.

- **Four token buckets** — uncached input, cache read, cache write, output — each with its own price. Total input = the three input buckets added together (what the cache experiment proved).
- **Money in `Decimal`, built from strings:** `Decimal("0.10")`, never `Decimal(0.10)` — the float is already inexact before `Decimal` sees it. `sum(..., Decimal(0))`: the second argument is the start value; without it an empty sum returns `int` 0.
- **`None` means "unknown", not $0.** A model with no price gives `cost = None`; `total_cost` is `None` if any turn is unknown (skipping those turns would understate the total); `summary()` still shows turns and tokens and says "cost unknown". Check with `is None`, not `not x` — `not` is also true for a real $0.
- **One adapter per response format, not per company:** Claude and Ollama both answer in the Messages API format, so `usage_from_messages_api` serves both. It keeps the SDK's field names in one place; `or 0` turns fields the server didn't send (`None`) into 0. An OpenAI-format response would need its own adapter.
- **Ask the right question:** `price_for(provider, model)` answers "what does this provider charge?" (Ollama: always free). `estimate_on(model)` answers "what would these tokens cost on model X?" — it must use X's price and ignore the turn's provider. Mixing the two made the Haiku estimate $0 on Ollama for three rounds of fixes.
- **mypy passing ≠ correct.** Types fitted while `estimate_on` returned $0 and `price_for` raised `KeyError`. Running the code on a sample turn, and a hand calculation, found what the type checker couldn't.
- **`dict[key]` vs `dict.get(key)`:** `[]` raises `KeyError` for a missing key; `.get()` returns `None`. `PRICES[model] or None` still raises: the lookup fails before `or` runs — `or` handles falsy values, not errors.
- **Python details:** keywords are lowercase (`not`, not `Not`); a comprehension's variable exists only inside its own brackets; a generator expression `(x for x in ...)` yields values one at a time without building a list; `for _ in range(2)` when the loop value isn't used; `@property` for cheap, side-effect-free values, a method returning `str` for reports — compute and return, let the caller print.
- **Hand check** (cold then warm, 2 turns, priced on Haiku): (44 × 0.10 + 42 × 0.01 + 108 × 0.50) ÷ 1,000,000 = $0.00005882 — matched `estimate_on` exactly.

### Interview talking points
- **What is a token?** The unit a model reads and writes: a word, part of a word or a character, mapped to an integer id. Pricing, context limits and `max_tokens` are all counted in tokens.
- **Why is the API stateless?** Each request carries the whole conversation; the server keeps nothing between calls. Longer chats cost more per turn, which is why caching and context management matter.
- **Input vs output pricing.** Output tokens cost several times more than input (Claude: 5×), because each one is generated in sequence; input is processed in parallel.
- **What does prompt caching save?** Re-processing a repeated prompt prefix. Put stable content (system prompt, tools, documents) first; prove it works with `cache_read_input_tokens`.
- **Why does the same prompt give different answers?** Sampling from a probability distribution. Consequence: evals compare meaning and run cases several times.
- **What does `stop_reason` tell you?** Why generation stopped: `end_turn` (finished), `max_tokens` (truncated), `tool_use` (wants a tool), `refusal`, and others. Always check it before trusting the content.
- **What does a system prompt do?** Sets role, tone and rules for the whole conversation. It steers behaviour but doesn't change the model's knowledge.
- **`pyproject.toml` vs lockfile.** Allowed version ranges vs the exact resolved set, for reproducible installs.
- **How do you manage configuration and secrets?** Environment variables (12-factor style), `.env` locally and never committed, `.env.example` as documentation, a secrets manager in production. Validate all config at startup and fail fast.
- **Why are Python type hints useful if they're not enforced?** Documentation for readers and editors, and a type checker (mypy) catches mismatches before runtime, such as `str | None` passed where a `str` is required.
- **How do you track LLM cost?** Read `usage` from every response, split into uncached input, cache reads, cache writes and output, multiply each by the model's per-million price (in `Decimal`), and log it per request. Unknown prices are reported as unknown, never as $0. Normalise each provider's usage format with a small adapter.
- **How do you know code is correct when the type checker passes?** Types only prove the pieces fit. Run it on known inputs and compare with a result worked out by hand — later, as automated tests.
