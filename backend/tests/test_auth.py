"""Local accounts and SQL-enforced document access with synthetic records."""

import json
import os
from datetime import date

import pytest
from fastapi.testclient import TestClient

from docmind import auth, db
from docmind.api import create_app
from docmind.config import Settings
from docmind.retrieval import search_chunks, search_summaries


class FakeEmbedder:
    model_name = "BAAI/bge-small-en-v1.5"
    dimensions = 384

    def embed(self, texts):
        return [[1.0] + [0.0] * 383 for _ in texts]


class FakeProvider:
    def expand_queries(self, question):
        return []

    def answer(self, prompt):
        return "The visible policy grants leave [S1]."


class FakeReranker:
    def score(self, question, passages):
        return [1.0] * len(passages)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is required for PostgreSQL integration tests")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    settings = Settings.from_env()
    db.initialize_schema(url)
    with db.connect(url) as connection:
        connection.execute("TRUNCATE documents, users CASCADE")
        connection.execute("DELETE FROM roles WHERE name NOT IN ('admin', 'viewer')")
        auth.create_user(connection, "localadmin", "synthetic-password-123", ["admin"])
    app = create_app(settings, embedder=FakeEmbedder(), answer_provider=FakeProvider(),
                     reranker=FakeReranker())
    with TestClient(app) as client:
        yield settings, client
    with db.connect(url) as connection:
        connection.execute("TRUNCATE documents, users CASCADE")
        connection.execute("DELETE FROM roles WHERE name NOT IN ('admin', 'viewer')")


def _login(client, username, password):
    response = client.post("/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


def _index(settings, document_id, text):
    vector = db.vector_literal([1.0] + [0.0] * 383, 384)
    with db.connect(settings.database_url) as connection:
        connection.execute(
            """INSERT INTO chunks (document_id, ordinal, content, page_number, section,
               locator, token_count, embedding_model, embedding)
               VALUES (%s, 0, %s, NULL, 'Policy', 'text lines 1-1', 6, %s, %s::vector)""",
            (document_id, text, settings.embedding_model, vector),
        )
        connection.execute(
            """INSERT INTO document_summaries
               (document_id, content, summary_provider, summary_model, embedding_model,
                embedding) VALUES (%s, %s, 'test', 'test', %s, %s::vector)""",
            (document_id, text, settings.embedding_model, vector),
        )
        connection.execute("UPDATE documents SET status = 'ready' WHERE id = %s",
                           (document_id,))


def test_login_logout_expiry_and_admin_gate(setup):
    _, client = setup
    assert client.get("/documents").status_code == 401
    assert client.post("/auth/login", json={"username": "localadmin",
                                            "password": "wrong-password"}).status_code == 401
    admin = _login(client, "localadmin", "synthetic-password-123")
    assert client.get("/auth/me", headers=admin).json()["roles"] == ["admin"]
    created = client.post("/admin/users", json={"username": "readerone",
                                               "password": "synthetic-reader-123",
                                               "roles": ["viewer"]}, headers=admin)
    assert created.status_code == 201
    viewer = _login(client, "readerone", "synthetic-reader-123")
    assert client.get("/admin/users", headers=viewer).status_code == 403
    assert client.post("/upload", files={"file": ("p.txt", b"synthetic", "text/plain")},
                       headers=viewer).status_code == 403
    assert client.post("/auth/logout", headers=viewer).status_code == 204
    assert client.get("/auth/me", headers=viewer).status_code == 401
    with db.connect(os.environ["TEST_DATABASE_URL"]) as connection:
        connection.execute("UPDATE sessions SET expires_at = now() - interval '1 minute'")
    assert client.get("/auth/me", headers=admin).status_code == 401


def test_overlapping_roles_filter_all_read_paths_and_search_sql(setup):
    settings, client = setup
    admin = _login(client, "localadmin", "synthetic-password-123")
    for role in ("team_a", "team_b"):
        assert client.post("/admin/roles", json={"name": role}, headers=admin).status_code == 201
    created = client.post("/admin/users", json={"username": "memberone",
                                               "password": "synthetic-reader-123",
                                               "roles": ["team_a", "team_b"]},
                          headers=admin)
    assert created.status_code == 201
    user_id = created.json()["id"]
    viewer = _login(client, "memberone", "synthetic-reader-123")
    ids = []
    for number in range(3):
        content = f"Annual leave policy {number}: fictional allowance.\n".encode()
        response = client.post("/upload", files={"file": (f"policy-{number}.txt", content,
                                                        "text/plain")},
                               data={"document_date": date(2025, 1, number + 1).isoformat()},
                               headers=admin)
        assert response.status_code == 202, response.text
        document_id = response.json()["id"]
        _index(settings, document_id, content.decode())
        ids.append(document_id)
    assert client.post(f"/documents/{ids[0]}/grants/team_a",
                       headers=admin).status_code == 200
    assert client.post(f"/documents/{ids[1]}/grants/team_b",
                       headers=admin).status_code == 200
    assert len(client.get("/documents", headers=admin).json()) == 3
    assert {row["id"] for row in client.get("/documents", headers=viewer).json()} == set(ids[:2])
    assert client.get(f"/documents/{ids[2]}", headers=viewer).status_code == 404
    assert client.get(f"/documents/{ids[2]}/chunks", headers=viewer).status_code == 404
    assert client.get(f"/documents/{ids[0]}/chunks", headers=viewer).status_code == 200
    vector = db.vector_literal([1.0] + [0.0] * 383, 384)
    with db.connect(settings.database_url) as connection:
        summaries = search_summaries(connection, vector, settings.embedding_model, None,
                                     user_id=user_id)
        chunks = search_chunks(connection, "annual leave", vector, settings.embedding_model,
                               None, None, hybrid=True, user_id=user_id)
    assert {str(row["document_id"]) for row in summaries} == set(ids[:2])
    assert {str(row["document_id"]) for group in chunks for row in group} == set(ids[:2])
    answer = client.post("/ask", json={"question": "annual leave"}, headers=viewer)
    events = [json.loads(line[6:]) for line in answer.text.splitlines()
              if line.startswith("data: ")]
    sources = next(event["sources"] for event in events if event["type"] == "sources")
    assert {source["document_id"] for source in sources} == set(ids[:2])
    assert client.delete(f"/documents/{ids[0]}/grants/team_a",
                         headers=admin).status_code == 200
    assert {row["id"] for row in client.get("/documents", headers=viewer).json()} == {ids[1]}
