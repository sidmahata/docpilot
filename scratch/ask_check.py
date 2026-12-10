from docpilot.ask import Answer, ask
from docpilot.config import load_settings
from docpilot.db import connect
from docpilot.llm import make_client

settings = load_settings()

# print(search(conn, "what is a facade?"))

with connect(settings.database_url) as conn:
    answer: Answer = ask(conn, make_client(settings), settings.model, "eager loading")
    print(answer.text)
