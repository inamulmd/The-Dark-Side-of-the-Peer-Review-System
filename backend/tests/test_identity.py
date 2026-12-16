"""PostgreSQL integration tests. Never connect to the development database."""

import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

os.environ["PEERLENS_TEST"] = "1"

from app import auth
from app.config import settings
from app.db import bind_actor, transaction
from app.main import app
from app.security import COOKIE

ROOT = "/api/v1"
PASSWORD = "synthetic test phrase 4242"
ORIGIN = "http://127.0.0.1:3100"


@pytest.fixture
def mailbox(monkeypatch):
    assert settings().url().database == "peerlens_test"
    messages = {}
    monkeypatch.setattr(
        auth, "send_link", lambda email, kind, token: messages.update({(email, kind): token})
    )
    with transaction() as conn:
        conn.execute(text("DELETE FROM limits"))
    return messages


def fresh():
    return TestClient(app, headers={"Origin": ORIGIN})


def account(mailbox):
    client = fresh()
    email = f"synthetic-{uuid4().hex}@example.org"
    credentials = {"email": email, "password": PASSWORD}
    registration = {**credentials, "display_name": "Test Researcher"}
    assert (
        client.post(ROOT + "/auth/register", json={**registration, "role": "admin"}).status_code
        == 422
    )
    result = client.post(ROOT + "/auth/register", json=registration)
    assert result.status_code == 202 and "token" not in result.text
    assert client.post(ROOT + "/auth/login", json=credentials).status_code == 401
    token = {"token": mailbox[email, "verify"]}
    assert client.post(ROOT + "/auth/verify", json=token).status_code == 204
    assert client.post(ROOT + "/auth/verify", json=token).status_code == 422
    res = client.post(ROOT + "/auth/login", json=credentials)
    assert res.status_code == 200, res.text
    assert "HttpOnly" in res.headers["set-cookie"]
    assert res.json()["roles"] == ["author"]
    client.headers["x-csrf-token"] = res.json()["csrf"]
    return client, res.json()


def test_profile_isolation_and_stale_write(mailbox):
    client, me = account(mailbox)
    peer, other = account(mailbox)
    domain = client.get(ROOT + "/domains").json()["items"][0]["id"]
    data = {
        "bio": "Private profile",
        "domain_ids": [domain],
        "affiliations": [{"name": "Test Lab", "starts": "2023-01-01"}],
    }
    url = ROOT + "/profile"
    assert client.patch(url, json=data).status_code == 428
    headers = {"If-Match": '"1"'}
    assert (
        client.patch(
            url, json=data, headers={**headers, "Origin": "https://unrelated.example"}
        ).status_code
        == 403
    )
    assert (
        client.patch(url, json=data, headers={**headers, "X-CSRF-Token": "wrong"}).status_code
        == 403
    )
    save = client.patch(url, json=data, headers=headers)
    assert save.status_code == 200, save.text
    assert client.patch(url, json=data, headers=headers).status_code == 412
    assert client.get(ROOT + "/dashboard").json()["counts"]["institutions"] == 1
    assert peer.get(ROOT + "/dashboard").json()["counts"]["institutions"] == 0
    assert peer.get(ROOT + "/auth/me").json()["bio"] == ""
    assert client.get(ROOT + "/admin/users").status_code == 403
    assert client.post(ROOT + "/auth/role", json={"role": "admin"}).status_code == 403
    assert (
        peer.patch(url, json={"account": me["id"], "bio": "bad"}, headers=headers).status_code
        == 422
    )
    with transaction() as conn:
        assert conn.scalar(text("SELECT current_user")) == "peerlens_api"
        assert not conn.scalar(
            text("SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname=current_user")
        )
        assert conn.scalar(text("SELECT count(*) FROM profiles")) == 0
        assert conn.scalar(text("SELECT count(*) FROM users")) == 0
        bind_actor(conn, me["id"], "author")
        assert conn.scalar(text("SELECT count(*) FROM users")) == 1
        assert (
            conn.scalar(
                text("SELECT count(*) FROM credentials WHERE account=:id"), {"id": other["id"]}
            )
            == 0
        )
        assert conn.scalar(text("SELECT bio FROM profiles")) == "Private profile"
        bind_actor(conn, other["id"], "admin")
        assert conn.scalar(text("SELECT count(*) FROM profiles")) == 0
        assert conn.execute(text("UPDATE profiles SET bio='bad'")).rowcount == 0
    with transaction() as conn:
        assert conn.scalar(text("SELECT principal()")) is None


def test_grants_revoke_sessions_and_notices(mailbox):
    admin, person = account(mailbox)
    user, target = account(mailbox)
    owner = create_engine(settings().url(migration=True))
    with owner.begin() as conn:
        conn.execute(
            text("INSERT INTO user_roles(account,role) VALUES (:id,'admin')"), {"id": person["id"]}
        )
    owner.dispose()
    r = admin.post(ROOT + "/auth/role", json={"role": "admin"})
    assert r.status_code == 200, r.text
    admin.headers["x-csrf-token"] = r.json()["csrf"]
    url = ROOT + "/admin/users/"
    headers = {"If-Match": '"1"'}
    change = {"roles": ["author", "reviewer", "editor"], "status": "active"}
    assert admin.patch(url + person["id"], headers=headers, json=change).status_code == 403
    assert admin.patch(url + target["id"], headers=headers, json=change).status_code == 200
    assert user.get(ROOT + "/auth/me").status_code == 401
    login = user.post(
        ROOT + "/auth/login", json={"email": target["email"], "password": PASSWORD}
    ).json()
    assert user.get(ROOT + "/notifications").json()["items"] == []
    for role in ("editor", "reviewer"):
        user.headers["x-csrf-token"] = login["csrf"]
        login = user.post(ROOT + "/auth/role", json={"role": role}).json()
        assert user.get(ROOT + "/dashboard").json()["role"] == role
        note = user.get(ROOT + "/notifications").json()["items"][0]
        path = ROOT + "/notifications/" + note["id"]
        assert admin.patch(path, json={"read": True}).status_code == 404
        user.headers["x-csrf-token"] = login["csrf"]
        assert user.patch(path, json={"read": True}).status_code == 204
        assert user.get(ROOT + "/dashboard").json()["counts"]["unread"] == 0
    assert (
        admin.patch(
            url + target["id"],
            headers={"If-Match": '"2"'},
            json={"roles": ["author"], "status": "disabled"},
        ).status_code
        == 200
    )
    assert user.get(ROOT + "/dashboard").status_code == 401
    assert (
        user.post(
            ROOT + "/auth/login", json={"email": target["email"], "password": PASSWORD}
        ).status_code
        == 401
    )
    assert "password_hash" not in admin.get(ROOT + "/admin/users").text
    assert "access_changed" in admin.get(ROOT + "/admin/audit").text


def test_password_reset_rotation_logout(mailbox):
    client, me = account(mailbox)
    prior = client.cookies[COOKIE]
    session = client.post(ROOT + "/auth/refresh")
    assert session.status_code == 200 and client.cookies[COOKIE] != prior
    old = fresh()
    old.cookies.set(COOKIE, prior)
    assert old.get(ROOT + "/auth/me").status_code == 401
    email = me["email"]
    assert client.post(ROOT + "/auth/forgot", json={"email": email}).status_code == 202
    body = {"token": mailbox[email, "reset"], "new_password": PASSWORD + "-changed"}
    assert client.post(ROOT + "/auth/reset", json=body).status_code == 204
    assert client.post(ROOT + "/auth/reset", json=body).status_code == 422
    assert client.get(ROOT + "/auth/me").status_code == 401
    result = client.post(
        ROOT + "/auth/login", json={"email": email, "password": body["new_password"]}
    )
    client.headers["x-csrf-token"] = result.json()["csrf"]
    assert client.post(ROOT + "/auth/logout").status_code == 204
    assert client.get(ROOT + "/auth/me").status_code == 401


def test_expiry_and_limits(mailbox):
    client, me = account(mailbox)
    owner = create_engine(settings().url(migration=True))
    with owner.begin() as conn:
        conn.execute(
            text("""
            UPDATE credentials SET created_at=now()-interval '2 hours',expires=now()-interval '1 hour'
            WHERE account=:id
        """),
            {"id": me["id"]},
        )
    owner.dispose()
    assert client.get(ROOT + "/auth/me").status_code == 401
    for _ in range(6):
        result = client.post(
            ROOT + "/auth/login", json={"email": "absent@example.org", "password": "bad"}
        )
    assert result.status_code == 429 and "retry-after" in result.headers
    assert client.get(ROOT + "/health").json() == {"status": "ready"}
