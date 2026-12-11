"""Small PostgreSQL repository for upload and indexing state."""

import hashlib
import math
import os
import tempfile
from datetime import date
from importlib import resources
from pathlib import Path
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from docmind.config import Settings


ACCESS_SQL = """(
    EXISTS (SELECT 1 FROM user_roles ur JOIN roles r ON r.id = ur.role_id
            WHERE ur.user_id = %s AND r.name = 'admin')
    OR EXISTS (SELECT 1 FROM document_permissions dp
               JOIN user_roles ur ON ur.role_id = dp.role_id
               WHERE dp.document_id = d.id AND ur.user_id = %s)
)"""


def connect(database_url: str) -> psycopg.Connection:
    return psycopg.connect(database_url, row_factory=dict_row)


def initialize_schema(database_url: str) -> None:
    schema = resources.files("docmind").joinpath("schema.sql").read_text(encoding="utf-8")
    with connect(database_url) as connection:
        connection.execute(schema)


def vector_literal(values: list[float], dimensions: int) -> str:
    if len(values) != dimensions or not all(math.isfinite(value) for value in values):
        raise ValueError("Embedding has invalid dimension or non-finite value")
    return "[" + ",".join(format(value, ".9g") for value in values) + "]"


def save_upload(connection: psycopg.Connection, settings: Settings, filename: str,
                file_type: str, content: bytes, document_date: date | None) -> dict:
    digest = hashlib.sha256(content).hexdigest()
    existing = connection.execute(
        "SELECT * FROM documents WHERE content_sha256 = %s", (digest,)
    ).fetchone()
    if existing:
        return existing

    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    destination = settings.upload_dir / f"{digest}.{file_type}"
    if not destination.exists():
        with tempfile.NamedTemporaryFile(dir=settings.upload_dir, delete=False) as temporary:
            temporary.write(content)
            temporary_path = Path(temporary.name)
        try:
            os.replace(temporary_path, destination)
        finally:
            temporary_path.unlink(missing_ok=True)

    inserted = connection.execute(
        """INSERT INTO documents
           (filename, file_type, content_sha256, storage_path, document_date, date_source)
           VALUES (%s, %s, %s, %s, %s, %s)
           ON CONFLICT (content_sha256) DO NOTHING RETURNING *""",
        (filename, file_type, digest, str(destination), document_date,
         "upload" if document_date else None),
    ).fetchone()
    if inserted:
        return inserted
    return connection.execute(
        "SELECT * FROM documents WHERE content_sha256 = %s", (digest,)
    ).fetchone()


def list_documents(connection: psycopg.Connection, user_id: UUID) -> list[dict]:
    return connection.execute(
        f"""SELECT d.id, d.filename, d.file_type, d.content_sha256, d.document_date,
                  d.date_source,
                  d.status, d.error, d.created_at, d.processed_at,
                  count(c.id)::integer AS chunk_count,
                  s.content AS summary
           FROM documents d
           LEFT JOIN chunks c ON c.document_id = d.id
           LEFT JOIN document_summaries s ON s.document_id = d.id
           WHERE {ACCESS_SQL}
           GROUP BY d.id, s.content
           ORDER BY d.created_at DESC""",
        (user_id, user_id),
    ).fetchall()


def get_document(connection: psycopg.Connection, document_id: UUID, user_id: UUID) -> dict | None:
    return connection.execute(
        f"""SELECT d.id, d.filename, d.file_type, d.content_sha256, d.document_date,
                  d.date_source,
                  d.status, d.error, d.created_at, d.processed_at,
                  count(c.id)::integer AS chunk_count,
                  s.content AS summary
           FROM documents d
           LEFT JOIN chunks c ON c.document_id = d.id
           LEFT JOIN document_summaries s ON s.document_id = d.id
           WHERE d.id = %s AND {ACCESS_SQL}
           GROUP BY d.id, s.content""",
        (document_id, user_id, user_id),
    ).fetchone()


def claim_next_document(connection: psycopg.Connection) -> dict | None:
    document = connection.execute(
        """SELECT * FROM documents
           WHERE status = 'pending'
              OR (status = 'processing' AND started_at < now() - interval '30 minutes')
           ORDER BY created_at
           FOR UPDATE SKIP LOCKED LIMIT 1"""
    ).fetchone()
    if document:
        connection.execute(
            """UPDATE documents SET status = 'processing', started_at = now(), error = NULL
               WHERE id = %s""",
            (document["id"],),
        )
    return document


def mark_failed(connection: psycopg.Connection, document_id: UUID, error: Exception) -> None:
    connection.execute(
        "UPDATE documents SET status = 'failed', error = %s WHERE id = %s",
        (type(error).__name__, document_id),
    )


def retry_document(connection: psycopg.Connection, document_id: UUID) -> bool:
    return bool(connection.execute(
        """UPDATE documents SET status = 'pending', error = NULL, started_at = NULL
           WHERE id = %s AND status = 'failed' RETURNING id""",
        (document_id,),
    ).fetchone())


def save_index(connection: psycopg.Connection, document_id: UUID, *, document_date: date | None,
               date_source: str | None,
               chunks: list, chunk_vectors: list[list[float]], summary: str,
               summary_vector: list[float], embedding_model: str,
               dimensions: int, provider_name: str, summary_model: str) -> None:
    if len(chunks) != len(chunk_vectors):
        raise ValueError("Chunk and embedding counts differ")
    connection.execute("DELETE FROM chunks WHERE document_id = %s", (document_id,))
    connection.execute("DELETE FROM document_summaries WHERE document_id = %s", (document_id,))
    for ordinal, (chunk, vector) in enumerate(zip(chunks, chunk_vectors, strict=True)):
        connection.execute(
            """INSERT INTO chunks
               (document_id, ordinal, page_number, section, locator, content,
                token_count, embedding_model, embedding)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::vector)""",
            (document_id, ordinal, chunk.page_number, chunk.section, chunk.locator,
             chunk.content, chunk.token_count, embedding_model,
             vector_literal(vector, dimensions)),
        )
    connection.execute(
        """INSERT INTO document_summaries
           (document_id, content, summary_provider, summary_model, embedding_model, embedding)
           VALUES (%s, %s, %s, %s, %s, %s::vector)""",
        (document_id, summary, provider_name, summary_model, embedding_model,
         vector_literal(summary_vector, dimensions)),
    )
    connection.execute(
        """UPDATE documents SET document_date = coalesce(document_date, %s),
           date_source = coalesce(date_source, %s),
           status = 'ready', error = NULL, processed_at = now() WHERE id = %s""",
        (document_date, date_source, document_id),
    )
