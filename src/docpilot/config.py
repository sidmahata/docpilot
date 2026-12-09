import os
from dataclasses import dataclass

from dotenv import load_dotenv

DEFAULT_BASE_URLS = {
    "ollama": "http://localhost:11434",
    "anthropic": None,  # None -> the SDK uses Anthropic's own URL
}


def get_int_env(key: str, default: int) -> int:
    value = os.getenv(key) or default
    try:
        return int(value)
    except ValueError:
        raise ValueError(f"{key} must be an integer, got {value!r}") from None


@dataclass(frozen=True)
class Settings:
    provider: str
    model: str
    base_url: str | None
    max_tokens: int
    database_url: str


def load_settings() -> Settings:
    load_dotenv()

    provider = os.getenv("DOCPILOT_PROVIDER", "ollama")
    if provider not in DEFAULT_BASE_URLS:
        raise ValueError(
            f"DOCPILOT_PROVIDER must be one of {sorted(DEFAULT_BASE_URLS)}, got {provider!r}"
        )
    if provider == "anthropic" and not os.getenv("ANTHROPIC_API_KEY"):
        raise ValueError(
            "ANTHROPIC_API_KEY is not set; it is required when DOCPILOT_PROVIDER=anthropic"
        )

    model = os.getenv("DOCPILOT_MODEL")
    if not model:
        raise ValueError("DOCPILOT_MODEL is not set")

    base_url = os.getenv("DOCPILOT_BASE_URL") or DEFAULT_BASE_URLS[provider]

    database_url = (
        os.getenv("DOCPILOT_DATABASE_URL")
        or "postgresql://docpilot:docpilot@localhost:5432/docpilot"
    )

    max_tokens = get_int_env("DOCPILOT_MAX_TOKENS", 1024)

    return Settings(provider, model, base_url, max_tokens, database_url)
