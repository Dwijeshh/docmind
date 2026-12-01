CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    filename text NOT NULL,
    file_type text NOT NULL CHECK (file_type IN ('pdf', 'docx', 'txt')),
    content_sha256 char(64) NOT NULL UNIQUE,
    storage_path text NOT NULL,
    document_date date,
    date_source text CHECK (date_source IN ('upload', 'pdf_metadata', 'docx_metadata')),
    status text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'processing', 'ready', 'failed')),
    error text,
    created_at timestamptz NOT NULL DEFAULT now(),
    started_at timestamptz,
    processed_at timestamptz
);

CREATE TABLE IF NOT EXISTS roles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    external_subject text NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS user_roles (
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role_id uuid NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, role_id)
);

CREATE TABLE IF NOT EXISTS document_permissions (
    document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    role_id uuid NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    PRIMARY KEY (document_id, role_id)
);

CREATE TABLE IF NOT EXISTS chunks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    ordinal integer NOT NULL,
    page_number integer,
    section text,
    locator text NOT NULL,
    content text NOT NULL,
    token_count integer NOT NULL,
    embedding_model text NOT NULL,
    embedding vector(384) NOT NULL,
    search_text tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
    UNIQUE (document_id, ordinal)
);

CREATE TABLE IF NOT EXISTS document_summaries (
    document_id uuid PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
    content text NOT NULL,
    summary_provider text NOT NULL,
    summary_model text NOT NULL,
    embedding_model text NOT NULL,
    embedding vector(384) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS chunks_document_idx ON chunks(document_id);
CREATE INDEX IF NOT EXISTS chunks_search_gin_idx ON chunks USING gin(search_text);
CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw_idx
    ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS summaries_embedding_hnsw_idx
    ON document_summaries USING hnsw (embedding vector_cosine_ops);
