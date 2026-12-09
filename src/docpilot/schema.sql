CREATE TABLE IF NOT EXISTS chunks(
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    doc TEXT NOT NULL,
    title TEXT NOT NULL,
    heading_path TEXT[] NOT NULL,
    anchor TEXT NOT NULL,
    content TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    embedding VECTOR(768) NOT NULL,
    tsv TSVECTOR NOT NULL,
    UNIQUE(doc, anchor)
);

CREATE INDEX IF NOT EXISTS chunks_embedding_idx ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS chunks_tsv_idx ON chunks USING gin (tsv);