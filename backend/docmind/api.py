"""Authenticated local API for ingestion and grounded question answering."""

import json
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import PurePosixPath
from typing import Annotated, Callable
from uuid import UUID

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from psycopg.errors import UniqueViolation
from pydantic import BaseModel

from docmind import auth, db
from docmind.answering import NOT_FOUND, answer_prompt, source_payload, sufficient, validate_answer
from docmind.config import Settings
from docmind.embeddings import Embedder, SentenceTransformerEmbedder
from docmind.llm import AnswerProvider, make_summary_provider
from docmind.retrieval import CrossEncoderReranker, Reranker, Stages, retrieve, with_overrides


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


class StageOverrides(BaseModel):
    query_expansion: bool | None = None
    summary_search: bool | None = None
    hybrid_search: bool | None = None
    diversity: bool | None = None
    recency_boost: bool | None = None
    reranking: bool | None = None


class AskRequest(BaseModel):
    question: str
    stages: StageOverrides | None = None


class LoginRequest(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: UUID
    external_subject: str
    active: bool
    roles: list[str]


class UserCreate(LoginRequest):
    roles: list[str]


class RoleName(BaseModel):
    name: str


class GrantOut(BaseModel):
    roles: list[str]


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


def create_app(settings: Settings | None = None, *, embedder: Embedder | None = None,
               answer_provider: AnswerProvider | None = None, reranker: Reranker | None = None,
               allowed_documents: Callable[[], list[UUID] | None] | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        db.initialize_schema(settings.database_url)
        yield

    app = FastAPI(title="DocMind", version="0.1.0", lifespan=lifespan)
    models: dict[str, object] = {}

    def current_user(authorization: Annotated[str | None, Header()] = None) -> dict:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(401, "Sign in required", headers={"WWW-Authenticate": "Bearer"})
        token = authorization[7:]
        with db.connect(settings.database_url) as connection:
            user = auth.user_for_token(connection, token)
        if user is None:
            raise HTTPException(401, "Session expired or invalid",
                                headers={"WWW-Authenticate": "Bearer"})
        return user

    def admin_user(user: Annotated[dict, Depends(current_user)]) -> dict:
        if "admin" not in user["roles"]:
            raise HTTPException(403, "Admin role required")
        return user

    @app.post("/auth/login")
    def login(request: LoginRequest):
        with db.connect(settings.database_url) as connection:
            result = auth.login(connection, request.username, request.password)
        if result is None:
            raise HTTPException(401, "Invalid username or password")
        token, user = result
        return {"token": token, "user": UserOut.model_validate(user)}

    @app.get("/auth/me", response_model=UserOut)
    def me(user: Annotated[dict, Depends(current_user)]):
        return user

    @app.post("/auth/logout", status_code=204)
    def logout(authorization: Annotated[str, Header()],
               _: Annotated[dict, Depends(current_user)]):
        with db.connect(settings.database_url) as connection:
            auth.logout(connection, authorization[7:])

    @app.get("/admin/roles")
    def roles(_: Annotated[dict, Depends(admin_user)]):
        with db.connect(settings.database_url) as connection:
            return auth.list_roles(connection)

    @app.post("/admin/roles", status_code=201)
    def create_role(request: RoleName, _: Annotated[dict, Depends(admin_user)]):
        try:
            with db.connect(settings.database_url) as connection:
                return auth.create_role(connection, request.name)
        except (ValueError, UniqueViolation) as error:
            raise HTTPException(400, "Role name is invalid or already exists") from error

    @app.get("/admin/users", response_model=list[UserOut])
    def users(_: Annotated[dict, Depends(admin_user)]):
        with db.connect(settings.database_url) as connection:
            ids = connection.execute("SELECT id FROM users ORDER BY external_subject").fetchall()
            return [auth.get_user(connection, row["id"]) for row in ids]

    @app.post("/admin/users", response_model=UserOut, status_code=201)
    def create_user(request: UserCreate, _: Annotated[dict, Depends(admin_user)]):
        try:
            with db.connect(settings.database_url) as connection:
                return auth.create_user(connection, request.username,
                                        request.password, request.roles)
        except (ValueError, UniqueViolation) as error:
            raise HTTPException(400, "Invalid user, password, or role") from error

    @app.post("/admin/users/{user_id}/roles/{role_name}", response_model=UserOut)
    def add_user_role(user_id: UUID, role_name: str,
                      _: Annotated[dict, Depends(admin_user)]):
        with db.connect(settings.database_url) as connection:
            if not auth.add_user_role(connection, user_id, role_name):
                raise HTTPException(404, "User or role not found, or role already assigned")
            return auth.get_user(connection, user_id)

    def event(kind: str, **payload) -> str:
        return f"data: {json.dumps({'type': kind, **payload})}\n\n"

    @app.post("/ask")
    def ask(request: AskRequest, user: Annotated[dict, Depends(current_user)]):
        question = request.question.strip()
        if not question or len(question) > 2000:
            raise HTTPException(400, "Question must be 1 to 2000 characters")
        stages = with_overrides(Stages.from_settings(settings),
                                request.stages.model_dump() if request.stages else {})

        def stream():
            try:
                if embedder is None and "embedder" not in models:
                    models["embedder"] = SentenceTransformerEmbedder(
                        settings.embedding_model, settings.embedding_dimensions)
                if answer_provider is None and "provider" not in models:
                    models["provider"] = make_summary_provider(settings)
                active_embedder = embedder or models["embedder"]
                active_provider = answer_provider or models["provider"]
                active_reranker = reranker
                if stages.reranking and active_reranker is None:
                    if "reranker" not in models:
                        models["reranker"] = CrossEncoderReranker(settings.reranker_model)
                    active_reranker = models["reranker"]
                allowed_ids = allowed_documents() if allowed_documents else None
                passages = retrieve(question, settings, active_embedder, active_provider,
                                    active_reranker, stages, allowed_ids, user_id=user["id"])
                if not sufficient(passages, settings.minimum_evidence_similarity):
                    yield event("answer", text=NOT_FOUND)
                    yield event("done")
                    return
                sources = source_payload(passages)
                raw = active_provider.answer(answer_prompt(question, sources))
                answer = validate_answer(raw, sources)
                if answer == NOT_FOUND:
                    yield event("answer", text=NOT_FOUND)
                else:
                    yield event("sources", sources=sources)
                    for offset in range(0, len(answer), 160):
                        yield event("answer", text=answer[offset:offset + 160])
                yield event("done")
            except Exception:
                yield event("error", message="Answer generation failed")

        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache"})

    @app.get("/health")
    def health() -> dict[str, str]:
        with db.connect(settings.database_url) as connection:
            connection.execute("SELECT 1")
        return {"status": "ok"}

    @app.post("/upload", response_model=DocumentOut, status_code=202)
    def upload(file: Annotated[UploadFile, File()],
               _: Annotated[dict, Depends(admin_user)],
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
            response = db.get_document(connection, document["id"], _["id"])
        return response

    @app.get("/documents", response_model=list[DocumentOut])
    def documents(user: Annotated[dict, Depends(current_user)]):
        with db.connect(settings.database_url) as connection:
            return db.list_documents(connection, user["id"])

    @app.get("/documents/{document_id}", response_model=DocumentOut)
    def document(document_id: UUID, user: Annotated[dict, Depends(current_user)]):
        with db.connect(settings.database_url) as connection:
            result = db.get_document(connection, document_id, user["id"])
        if result is None:
            raise HTTPException(404, "Document not found")
        return result

    @app.get("/documents/{document_id}/chunks", response_model=list[ChunkOut])
    def document_chunks(document_id: UUID, user: Annotated[dict, Depends(current_user)]):
        with db.connect(settings.database_url) as connection:
            if db.get_document(connection, document_id, user["id"]) is None:
                raise HTTPException(404, "Document not found")
            return connection.execute(
                f"""SELECT c.ordinal, c.content, c.page_number, c.section, c.locator,
                          c.token_count, c.embedding_model FROM chunks c
                   JOIN documents d ON d.id = c.document_id
                   WHERE c.document_id = %s AND {db.ACCESS_SQL}
                   ORDER BY c.ordinal""",
                (document_id, user["id"], user["id"]),
            ).fetchall()

    @app.post("/documents/{document_id}/retry", response_model=DocumentOut)
    def retry(document_id: UUID, user: Annotated[dict, Depends(admin_user)]):
        with db.connect(settings.database_url) as connection:
            if db.get_document(connection, document_id, user["id"]) is None:
                raise HTTPException(404, "Document not found")
            if not db.retry_document(connection, document_id):
                raise HTTPException(409, "Only failed documents can be retried")
            return db.get_document(connection, document_id, user["id"])

    @app.get("/documents/{document_id}/grants", response_model=GrantOut)
    def grants(document_id: UUID, user: Annotated[dict, Depends(admin_user)]):
        with db.connect(settings.database_url) as connection:
            if db.get_document(connection, document_id, user["id"]) is None:
                raise HTTPException(404, "Document not found")
            return {"roles": auth.list_document_roles(connection, document_id)}

    @app.post("/documents/{document_id}/grants/{role_name}", response_model=GrantOut)
    def grant(document_id: UUID, role_name: str,
              user: Annotated[dict, Depends(admin_user)]):
        with db.connect(settings.database_url) as connection:
            if db.get_document(connection, document_id, user["id"]) is None:
                raise HTTPException(404, "Document not found")
            if not auth.grant_document_role(connection, document_id, role_name):
                raise HTTPException(404, "Role not found or already granted")
            return {"roles": auth.list_document_roles(connection, document_id)}

    @app.delete("/documents/{document_id}/grants/{role_name}", response_model=GrantOut)
    def revoke_grant(document_id: UUID, role_name: str,
                     user: Annotated[dict, Depends(admin_user)]):
        with db.connect(settings.database_url) as connection:
            if db.get_document(connection, document_id, user["id"]) is None:
                raise HTTPException(404, "Document not found")
            if not auth.revoke_document_role(connection, document_id, role_name):
                raise HTTPException(404, "Role grant not found")
            return {"roles": auth.list_document_roles(connection, document_id)}

    return app


app = create_app()
