import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from main import app, database


@pytest.fixture
def client(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'test.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    command.upgrade(Config("alembic.ini"), "head")
    engine = create_engine(url)

    def test_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[database] = test_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def auth(client, username):
    credentials = {"username": username, "password": "test-password"}
    assert client.post("/auth/register", json=credentials).status_code == 201
    token = client.post("/auth/login", json=credentials).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_create_session(client):
    owner = auth(client, "alice")
    response = client.post("/chat/session", headers=owner)
    assert response.status_code == 201
    assert response.json()["id"] > 0


def test_message_persists_both_sides(client):
    owner = auth(client, "alice")
    session_id = client.post("/chat/session", headers=owner).json()["id"]
    payload = {"session_id": session_id, "message": "Где доставка?"}
    reply = client.post("/chat/message", json=payload, headers=owner).json()["reply"]
    history = client.get(f"/chat/history/{session_id}", headers=owner).json()
    assert [(item["sender"], item["text"]) for item in history] == [
        ("user", payload["message"]),
        ("bot", reply),
    ]


def test_history_is_private(client):
    owner = auth(client, "alice")
    other = auth(client, "bobby")
    session_id = client.post("/chat/session", headers=owner).json()["id"]
    assert client.get(f"/chat/history/{session_id}", headers=other).status_code == 404
    assert client.get(f"/chat/history/{session_id}", headers=owner).json() == []
