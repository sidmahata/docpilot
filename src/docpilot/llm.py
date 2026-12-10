import anthropic

from docpilot.config import Settings


def make_client(settings: Settings) -> anthropic.Anthropic:
    if settings.provider == "ollama":
        return anthropic.Anthropic(base_url=settings.base_url, api_key="ollama")
    return anthropic.Anthropic()
