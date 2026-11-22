import anthropic
from docpilot import config

settings = config.load_settings()

print(settings)


if settings.provider == "ollama":
    client = anthropic.Anthropic(
        base_url=settings.base_url,
        api_key="ollama",
    )
else:
    client = anthropic.Anthropic()

response = client.messages.create(
    model=settings.model,
    max_tokens=settings.max_tokens,
    # system="You are a PHD scholar.",
    messages=[
        {"role": "user", "content": "What is a token in LLM, One sentence."},
    ],
)

for block in response.content:
    if block.type == "text":
        print(block.text)

print(response.stop_reason, response.usage)
