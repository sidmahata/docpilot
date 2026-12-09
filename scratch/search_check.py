from docpilot.config import load_settings
from docpilot.db import connect
from docpilot.search import search

conn = connect(load_settings().database_url)

# print(search(conn, "what is a facade?"))

for r in search(conn, "are facades static functions or they just look like static?"):
    print(f"{r.distance:.3f}  {r.chunk.doc}#{r.chunk.anchor}  {' > '.join(r.chunk.heading_path)}")