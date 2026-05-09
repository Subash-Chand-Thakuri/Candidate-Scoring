import os
import sys

import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
os.environ.setdefault("AWS_SESSION_TOKEN", "testing")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app import database
from app.auth import hash_password
from app.main import app
from app.repository import create_user


@pytest.fixture(autouse=True)
def dynamodb_table():
    with mock_aws():
        database.reset_resource()
        database.ensure_table_exists()
        table = database.get_table()
        create_user(
            table,
            email="admin@test.local",
            password_hash=hash_password("admin123"),
            role="admin",
        )
        yield
        database.reset_resource()


def _login(client: TestClient, email: str, password: str) -> str:
    res = client.post("/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_create_and_fetch_candidate():
    client = TestClient(app)

    register = client.post("/auth/register", json={"email": "reviewer1@test.local", "password": "reviewer123"})
    assert register.status_code == 201, register.text
    admin_token = _login(client, "admin@test.local", "admin123")

    create = client.post(
        "/candidates",
        headers=_auth_header(admin_token),
        json={
            "name": "Alice",
            "email": "alice@example.com",
            "role_applied": "Full Stack Engineer",
            "status": "new",
            "skills": ["react", "python"],
            "internal_notes": "internal",
        },
    )
    assert create.status_code == 201, create.text
    candidate_id = create.json()["id"]
    assert isinstance(candidate_id, str)

    detail = client.get(f"/candidates/{candidate_id}", headers=_auth_header(admin_token))
    assert detail.status_code == 200
    assert detail.json()["name"] == "Alice"
    assert detail.json()["internal_notes"] == "internal"


def test_reviewer_cannot_see_other_reviewer_scores():
    client = TestClient(app)

    reg1 = client.post("/auth/register", json={"email": "reviewer2@test.local", "password": "reviewer123"})
    assert reg1.status_code == 201
    reg2 = client.post("/auth/register", json={"email": "reviewer3@test.local", "password": "reviewer123"})
    assert reg2.status_code == 201
    token1 = reg1.json()["access_token"]
    token2 = reg2.json()["access_token"]
    admin_token = _login(client, "admin@test.local", "admin123")

    create = client.post(
        "/candidates",
        headers=_auth_header(admin_token),
        json={
            "name": "Bob",
            "email": "bob@example.com",
            "role_applied": "Backend Engineer",
            "status": "new",
            "skills": ["fastapi"],
        },
    )
    assert create.status_code == 201
    candidate_id = create.json()["id"]

    submit_score = client.post(
        f"/candidates/{candidate_id}/scores",
        headers=_auth_header(token1),
        json={"category": "communication", "score": 4, "note": "clear"},
    )
    assert submit_score.status_code == 201

    detail_for_other_reviewer = client.get(f"/candidates/{candidate_id}", headers=_auth_header(token2))
    assert detail_for_other_reviewer.status_code == 200
    assert detail_for_other_reviewer.json()["scores"] == []
