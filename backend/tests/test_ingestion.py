import os

import pytest
from fastapi.testclient import TestClient

from docmind import auth, db
from docmind.api import create_app
from docmind.config import Settings
from docmind.pipeline import run_once


class WordTokenizer:
    def __init__(self):
        self.words = []

    def encode(self, text, *, add_special_tokens=False):
        start = len(self.words)
        self.words.extend(text.split())
        return list(range(start, len(self.words)))

    def decode(self, tokens, *, skip_special_tokens=True):
        return " ".join(self.words[token] for token in tokens)


class FakeEmbedder:
    model_name = "test-384"
    dimensions = 384

    def embed(self, texts):
        return [[1.0] + [0.0] * 383 for _ in texts]


class FakeSummaryProvider:
    provider_name = "test"
    model_name = "test-summary"

    def summarize(self, filename, text):
        return "This is a synthetic policy. It describes leave for staff. It is for tests only."


@pytest.fixture
def settings(tmp_path, monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is required for PostgreSQL integration tests")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    result = Settings.from_env()
    db.initialize_schema(url)
    with db.connect(url) as connection:
        connection.execute("TRUNCATE documents CASCADE")
        connection.execute("TRUNCATE users CASCADE")
    yield result
    with db.connect(url) as connection:
        connection.execute("TRUNCATE documents CASCADE")
        connection.execute("TRUNCATE users CASCADE")


@pytest.fixture
def admin_headers(settings):
    with db.connect(settings.database_url) as connection:
        auth.create_user(connection, "localadmin", "synthetic-password-123", ["admin"])
        token, _ = auth.login(connection, "localadmin", "synthetic-password-123")
    return {"Authorization": f"Bearer {token}"}


def test_upload_deduplicate_index_and_retry(settings, admin_headers):
    app = create_app(settings)
    with TestClient(app) as client:
        payload = b"# Leave policy\nEmployees receive 20 days of annual leave.\n"
        first = client.post("/upload", files={"file": ("policy.txt", payload, "text/plain")},
                            headers=admin_headers)
        assert first.status_code == 202
        duplicate = client.post("/upload", files={"file": ("copy.txt", payload, "text/plain")},
                                headers=admin_headers)
        assert duplicate.status_code == 202
        assert duplicate.json()["id"] == first.json()["id"]
        assert first.json()["status"] == "pending"

        assert run_once(settings, FakeEmbedder(), WordTokenizer(), FakeSummaryProvider())
        indexed = client.get(f"/documents/{first.json()['id']}", headers=admin_headers)
        assert indexed.status_code == 200
        assert indexed.json()["status"] == "ready"
        assert indexed.json()["chunk_count"] == 1
        assert indexed.json()["summary"].startswith("This is a synthetic policy")
        chunks = client.get(f"/documents/{first.json()['id']}/chunks",
                            headers=admin_headers).json()
        assert chunks[0]["embedding_model"] == "test-384"
        assert chunks[0]["section"] == "Leave policy"
        assert client.post(f"/documents/{first.json()['id']}/retry",
                           headers=admin_headers).status_code == 409
        assert len(client.get("/documents", headers=admin_headers).json()) == 1

        with db.connect(settings.database_url) as connection:
            row = connection.execute(
                "SELECT search_text @@ plainto_tsquery('english', 'annual leave') AS matches "
                "FROM chunks WHERE document_id = %s", (first.json()["id"],)
            ).fetchone()
            assert row["matches"]
            indexes = connection.execute(
                "SELECT indexname FROM pg_indexes "
                "WHERE tablename IN ('chunks', 'document_summaries')"
            ).fetchall()
            names = {index["indexname"] for index in indexes}
            assert {"chunks_embedding_hnsw_idx", "summaries_embedding_hnsw_idx"} <= names


def test_upload_rejects_bad_and_oversized_files(settings, admin_headers):
    app = create_app(settings)
    with TestClient(app) as client:
        bad_pdf = client.post("/upload", files={"file": ("bad.pdf", b"no", "application/pdf")},
                              headers=admin_headers)
        bad_csv = client.post("/upload", files={"file": ("bad.csv", b"a,b", "text/csv")},
                              headers=admin_headers)
        bad_txt = client.post("/upload", files={"file": ("bad.txt", b"\x00", "text/plain")},
                              headers=admin_headers)
        assert (bad_pdf.status_code, bad_csv.status_code, bad_txt.status_code) == (400, 415, 400)
