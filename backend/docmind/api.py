"""Local development API for M1 uploads and indexing status."""

from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import PurePosixPath
from typing import Annotated
from uuid import UUID

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from docmind import db
from docmind.config import Settings


class DocumentOut(BaseModel):
    id: UUID
    filename: str
    file_type: str
    content_sha256: str
    document_date: date | None
    date_source: str | None
    status: str
    error: str | None
    created_at: datetime
    processed_at: datetime | None
    chunk_count: int
    summary: str | None


class ChunkOut(BaseModel):
    ordinal: int
    content: str
    page_number: int | None
    section: str | None
    locator: str
    token_count: int
    embedding_model: str


def _safe_filename(filename: str | None) -> str:
    safe = PurePosixPath((filename or "").replace("\\", "/")).name.strip()
    if not safe or safe in {".", ".."}:
        raise HTTPException(400, "A filename is required")
    return safe


def _validate_content(file_type: str, content: bytes) -> None:
    if not content:
        raise HTTPException(400, "Empty files are not accepted")
    if file_type == "pdf" and b"%PDF-" not in content[:1024]:
        raise HTTPException(400, "File is not a PDF")
    if file_type == "docx" and not content.startswith(b"PK"):
        raise HTTPException(400, "File is not a DOCX archive")
    if file_type == "txt":
        if b"\x00" in content:
            raise HTTPException(400, "TXT file contains binary data")
        try:
            content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise HTTPException(400, "TXT must be UTF-8") from error


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        db.initialize_schema(settings.database_url)
        yield

    app = FastAPI(title="DocMind", version="0.1.0", lifespan=lifespan)

    @app.get("/health")
    def health() -> dict[str, str]:
        with db.connect(settings.database_url) as connection:
            connection.execute("SELECT 1")
        return {"status": "ok"}

    @app.post("/upload", response_model=DocumentOut, status_code=202)
    def upload(file: Annotated[UploadFile, File()],
               document_date: Annotated[date | None, Form()] = None):
        filename = _safe_filename(file.filename)
        file_type = filename.rsplit(".", 1)[-1].lower()
        if file_type not in {"pdf", "docx", "txt"}:
            raise HTTPException(415, "Only PDF, DOCX, and TXT are supported")
        content = file.file.read(settings.max_upload_bytes + 1)
        if len(content) > settings.max_upload_bytes:
            raise HTTPException(413, "File exceeds MAX_UPLOAD_BYTES")
        _validate_content(file_type, content)
        with db.connect(settings.database_url) as connection:
            document = db.save_upload(connection, settings, filename, file_type,
                                      content, document_date)
            response = db.get_document(connection, document["id"])
        return response

    @app.get("/documents", response_model=list[DocumentOut])
    def documents():
        with db.connect(settings.database_url) as connection:
            return db.list_documents(connection)

    @app.get("/documents/{document_id}", response_model=DocumentOut)
    def document(document_id: UUID):
        with db.connect(settings.database_url) as connection:
            result = db.get_document(connection, document_id)
        if result is None:
            raise HTTPException(404, "Document not found")
        return result

    @app.get("/documents/{document_id}/chunks", response_model=list[ChunkOut])
    def document_chunks(document_id: UUID):
        with db.connect(settings.database_url) as connection:
            if db.get_document(connection, document_id) is None:
                raise HTTPException(404, "Document not found")
            return connection.execute(
                """SELECT ordinal, content, page_number, section, locator,
                          token_count, embedding_model FROM chunks
                   WHERE document_id = %s ORDER BY ordinal""",
                (document_id,),
            ).fetchall()

    @app.post("/documents/{document_id}/retry", response_model=DocumentOut)
    def retry(document_id: UUID):
        with db.connect(settings.database_url) as connection:
            if db.get_document(connection, document_id) is None:
                raise HTTPException(404, "Document not found")
            if not db.retry_document(connection, document_id):
                raise HTTPException(409, "Only failed documents can be retried")
            return db.get_document(connection, document_id)

    return app


app = create_app()
