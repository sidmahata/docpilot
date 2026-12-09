from pathlib import Path
from docpilot.chunker import iter_chunks
from docpilot.embed import document_text, query_text, embed, cosine


docs = Path("~/Development/laravel-docs").expanduser()
chunks = list(iter_chunks(docs))

eager = next(chunk for chunk in chunks if chunk.anchor=="eager-loading")
mail = next(chunk for chunk in chunks if chunk.doc=="mail")

vectors = embed([
    query_text("how do i eager load a relationship"),
    document_text(eager),
    document_text(mail),
])

print(cosine(vectors[0], vectors[1]))
print(cosine(vectors[0], vectors[2]))

