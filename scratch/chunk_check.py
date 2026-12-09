from pathlib import Path
from docpilot.chunker import iter_chunks

docs = Path("~/Development/laravel-docs").expanduser()
# text = Path("~/Development/laravel-docs/eloquent-relationships.md").expanduser().read_text()

# chunks = chunk_markdown(text, "eloquent-relationships")

# print(DATA_URI_IMAGE.sub(r"[image: \1]", "See ![Login screen](data:image/png;base64,AAAA) here."))

# print(len(chunks))
# for c in chunks[:8]:
#     print(c.anchor, "|", " > ".join(c.heading_path))

chunks = list(iter_chunks(docs))

print(len(chunks))

longest = max(chunks, key=lambda c: len(c.content))

print(len(longest.content), longest.doc, longest.anchor)