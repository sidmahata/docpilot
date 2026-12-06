import anthropic

client = anthropic.Anthropic(
    base_url="http://localhost:11434",
    api_key="ollama",
)

response = client.messages.create(
    model="llama3.2:3b",
    max_tokens=200,
    system="You are a PHD scholar.",
    messages=[
        {"role": "user", "content": "What is a token in LLM, One sentence."},
    ],
)

print(type(response))
print(response.content)
for block in response.content:
    print(block.text) if block.type == "text" else None
print(response.stop_reason)
print(response.usage)
