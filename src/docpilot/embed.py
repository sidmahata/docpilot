import hashlib
import math

import httpx

from docpilot.chunker import Chunk

OLLAMA_URL = "http://localhost:11434"
EMBED_URL = OLLAMA_URL + "/api/embed"
EMBED_MODEL = "nomic-embed-text"
EMBED_DIM = 768  # must match vector(768) in schema.sql


def cosine(a: list[float], b: list[float]) -> float:
    dot_product = sum(x * y for x, y in zip(a, b, strict=True))
    magnitude_a = math.sqrt(sum(x * x for x in a))
    magnitude_b = math.sqrt(sum(y * y for y in b))

    if magnitude_a == 0 or magnitude_b == 0:
        raise ValueError("zero-length vector")

    return dot_product / (magnitude_a * magnitude_b)


def document_text(chunk: Chunk) -> str:
    return f"search_document: {chunk.title} > {' > '.join(chunk.heading_path)}\n\n{chunk.content}"


def hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def query_text(question: str) -> str:
    return "search_query: " + question


def embed(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    r = (
        httpx.post(
            EMBED_URL,
            json={"model": EMBED_MODEL, "input": texts},
            timeout=60,
        )
        .raise_for_status()
        .json()
    )

    embeddings = r["embeddings"]
    if len(embeddings) != len(texts):
        raise ValueError(f"sent {len(texts)} texts, got {len(embeddings)} embeddings")
    if len(embeddings[0]) != EMBED_DIM:
        raise ValueError(f"expected {EMBED_DIM} dimensions, got {len(embeddings[0])}")

    return embeddings
