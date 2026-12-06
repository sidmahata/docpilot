import httpx
import math


def cosine(a: list[float], b: list[float]) -> float:
    dot_product = sum(x * y for x, y in zip(a, b, strict=True))
    magnitude_a = math.sqrt(sum(x * x for x in a))
    magnitude_b = math.sqrt(sum(y * y for y in b))

    if magnitude_a == 0 or magnitude_b == 0:
        raise ValueError("zero-length vector")

    return dot_product / (magnitude_a * magnitude_b)


url = "http://localhost:11434/api/embed"
query = "search_query: how do I eager load a relationship"
candidates = [
    "search_document: Use with() to load related models up front and avoid the N+1 problem",
    "search_document: whereHas filters results by the existence of a relationship",
    "search_document: Configure the mail driver in config/mail.php",
    "search_document: Eloquent relationships are defined as methods on your model",
    "search_document: The cat sat on the mat",
]

r = (
    httpx.post(
        url,
        json={"model": "nomic-embed-text", "input": [query] + candidates},
        timeout=1500,
    )
    .raise_for_status()
    .json()
)

query_vector = r["embeddings"][0]
candidate_vectors = r["embeddings"][1:]
pairs = [
    (cosine(query_vector, candidate_vector), candidate)
    for candidate, candidate_vector in zip(candidates, candidate_vectors, strict=True)
]

for score, text in sorted(pairs, reverse=True):
    print(f"{score:.3f} {text.removeprefix('search_document: ')}")
