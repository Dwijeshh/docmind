"""Environment-based configuration. Secrets are never stored in source."""

import os
from dataclasses import dataclass
from pathlib import Path


def _enabled(name: str, default: bool = True) -> bool:
    value = os.getenv(name, str(default)).lower()
    if value not in {"true", "false", "1", "0"}:
        raise ValueError(f"{name} must be true or false")
    return value in {"true", "1"}


@dataclass(frozen=True)
class Settings:
    database_url: str
    upload_dir: Path
    max_upload_bytes: int
    embedding_model: str
    embedding_dimensions: int
    chunk_tokens: int
    chunk_overlap_tokens: int
    llm_provider: str
    ollama_base_url: str
    ollama_model: str
    claude_model: str
    anthropic_api_key: str | None
    ocr_language: str
    ocr_min_chars: int
    worker_poll_seconds: float
    query_expansion_enabled: bool
    summary_search_enabled: bool
    hybrid_search_enabled: bool
    diversity_enabled: bool
    recency_boost_enabled: bool
    reranking_enabled: bool
    minimum_evidence_similarity: float
    reranker_model: str

    @classmethod
    def from_env(cls) -> "Settings":
        settings = cls(
            database_url=os.getenv(
                "DATABASE_URL", "postgresql://docmind:docmind@localhost:5432/docmind"
            ),
            upload_dir=Path(os.getenv("UPLOAD_DIR", "./data/uploads")),
            max_upload_bytes=int(os.getenv("MAX_UPLOAD_BYTES", str(20 * 1024 * 1024))),
            embedding_model=os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5"),
            embedding_dimensions=int(os.getenv("EMBEDDING_DIMENSIONS", "384")),
            chunk_tokens=int(os.getenv("CHUNK_TOKENS", "400")),
            chunk_overlap_tokens=int(os.getenv("CHUNK_OVERLAP_TOKENS", "60")),
            llm_provider=os.getenv("LLM_PROVIDER", "ollama").lower(),
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            ollama_model=os.getenv("OLLAMA_MODEL", "llama3.2"),
            claude_model=os.getenv("CLAUDE_MODEL", "claude-sonnet-4-5"),
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
            ocr_language=os.getenv("OCR_LANGUAGE", "eng"),
            ocr_min_chars=int(os.getenv("OCR_MIN_CHARS", "40")),
            worker_poll_seconds=float(os.getenv("WORKER_POLL_SECONDS", "2")),
            query_expansion_enabled=_enabled("QUERY_EXPANSION_ENABLED"),
            summary_search_enabled=_enabled("SUMMARY_SEARCH_ENABLED"),
            hybrid_search_enabled=_enabled("HYBRID_SEARCH_ENABLED"),
            diversity_enabled=_enabled("DIVERSITY_ENABLED"),
            recency_boost_enabled=_enabled("RECENCY_BOOST_ENABLED"),
            reranking_enabled=_enabled("RERANKING_ENABLED", False),
            minimum_evidence_similarity=float(os.getenv("MIN_EVIDENCE_SIMILARITY", "0.45")),
            reranker_model=os.getenv("RERANKER_MODEL", "cross-encoder/ms-marco-MiniLM-L6-v2"),
        )
        if not 300 <= settings.chunk_tokens <= 500:
            raise ValueError("CHUNK_TOKENS must be between 300 and 500")
        if not 0 <= settings.chunk_overlap_tokens < settings.chunk_tokens:
            raise ValueError("CHUNK_OVERLAP_TOKENS must be smaller than CHUNK_TOKENS")
        if settings.embedding_dimensions != 384:
            raise ValueError(
                "M1 schema uses 384-dimensional vectors; reindex/schema change required"
            )
        if settings.max_upload_bytes <= 0 or settings.worker_poll_seconds <= 0:
            raise ValueError("Upload size and poll interval must be positive")
        if settings.llm_provider not in {"ollama", "claude"}:
            raise ValueError("LLM_PROVIDER must be ollama or claude")
        if not 0 <= settings.minimum_evidence_similarity <= 1:
            raise ValueError("MIN_EVIDENCE_SIMILARITY must be between 0 and 1")
        return settings
