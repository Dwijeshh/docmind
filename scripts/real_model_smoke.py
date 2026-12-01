#!/usr/bin/env python3
"""Check the default local models against fictional documents in CI."""

import json
import re
import sys
import urllib.request
from pathlib import Path

BASE = "http://localhost:8000"
ROOT = Path(__file__).resolve().parents[1]


def request(path: str, payload: bytes, content_type: str) -> str:
    message = urllib.request.Request(
        BASE + path, data=payload, headers={"Content-Type": content_type}, method="POST"
    )
    with urllib.request.urlopen(message, timeout=600) as response:
        return response.read().decode("utf-8")


def upload(name: str, when: str) -> None:
    boundary = "docmind-synthetic-boundary"
    content = (ROOT / "samples" / name).read_bytes()
    payload = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="document_date"\r\n\r\n{when}\r\n'
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{name}"\r\n'
        "Content-Type: text/plain\r\n\r\n"
    ).encode() + content + f"\r\n--{boundary}--\r\n".encode()
    response = json.loads(request("/upload", payload, f"multipart/form-data; boundary={boundary}"))
    assert response["status"] == "pending", response
    print(f"Uploaded synthetic {name}: {response['id']}")


def events(question: str) -> list[dict]:
    body = request("/ask", json.dumps({"question": question}).encode(), "application/json")
    return [json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ")]


def verify() -> None:
    with urllib.request.urlopen(BASE + "/documents", timeout=30) as response:
        documents = json.load(response)
    assert len(documents) == 2, documents
    assert all(document["status"] == "ready" for document in documents), documents
    assert all(document["chunk_count"] > 0 and document["summary"] for document in documents)

    conflict = events("What do the 2024 and 2025 fictional policies say about annual leave?")
    assert conflict[-1]["type"] == "done", conflict
    source_events = [event for event in conflict if event["type"] == "sources"]
    assert source_events, conflict
    sources = source_events[0]["sources"]
    assert {source["document_date"] for source in sources} == {"2024-01-01", "2025-01-01"}
    assert all(source["highlighted_text"] for source in sources)
    answer = "".join(event["text"] for event in conflict if event["type"] == "answer")
    assert answer and "Not found" not in answer, conflict
    cited = set(re.findall(r"\[S\d+\]", answer))
    assert cited and cited <= {f"[{source['id']}]" for source in sources}, answer
    print("Real-model answer and source citations validated")

    absent = events("What is the submarine maintenance schedule?")
    answer = "".join(event["text"] for event in absent if event["type"] == "answer")
    assert answer == "Not found in the accessible documents.", absent
    print("Real-model not-found response validated")


if __name__ == "__main__":
    if sys.argv[1:] == ["upload"]:
        upload("leave-policy-2024.txt", "2024-01-01")
        upload("leave-policy-2025.txt", "2025-01-01")
    elif sys.argv[1:] == ["verify"]:
        verify()
    else:
        raise SystemExit("usage: real_model_smoke.py upload|verify")
