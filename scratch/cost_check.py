import anthropic

from docpilot import config, costs, cost_tracker

settings = config.load_settings()

print(settings)

if settings.provider == "ollama":
    client = anthropic.Anthropic(
        base_url=settings.base_url,
        api_key="ollama",
    )
else:
    client = anthropic.Anthropic()


tracker = cost_tracker.CostTracker()
for _ in range(2):
    response = client.messages.create(
        model=settings.model,
        max_tokens=settings.max_tokens,
        system="You are a PHD scholar.",
        messages=[
            {"role": "user", "content": "What is a token in LLM, One sentence."},
        ],
    )

    usage = costs.usage_from_messages_api(response.usage)

    turn = tracker.add(settings.provider, settings.model, usage)
    print(turn)


print(tracker.summary())
print(tracker.estimate_on("claude-haiku-5-5"))
print(tracker.estimate_on("gpt-5"))
