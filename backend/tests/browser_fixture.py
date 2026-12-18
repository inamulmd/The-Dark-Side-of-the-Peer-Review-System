"""Create synthetic browser accounts and a PDF in the disposable test environment."""

import base64
import json
import secrets
from uuid import uuid4

from sqlalchemy import create_engine, text

from app.config import settings
from app.security import hasher


def seed():
    if not settings().peerlens_test or settings().url().database != "peerlens_test":
        raise RuntimeError("Only the temporary test database is allowed.")
    from test_manuscripts import fixture_pdf

    password = secrets.token_hex(20)
    result = {"password": password, "pdf": base64.b64encode(fixture_pdf()).decode()}
    result["revision"] = base64.b64encode(fixture_pdf(pages=2)).decode()
    with create_engine(settings().url(migration=True)).begin() as conn:
        for role in ("author", "admin", "editor", "reviewer"):
            email = f"browser-{uuid4().hex}@example.org"
            result[role] = email
            name = "Browser " + role
            if role == "reviewer":
                name += " " + uuid4().hex[:8]
                result["reviewerName"] = name
            user = conn.scalar(
                text("""
              INSERT INTO users(email,display_name,password_hash,status,verified_at)
              VALUES (:email,:name,:hash,'active',now()) RETURNING id
            """),
                {"email": email, "name": name, "hash": hasher.hash(password)},
            )
            if role == "editor":
                result["editorId"] = str(user)
            for grant in {"author", role}:
                conn.execute(
                    text("INSERT INTO user_roles(account,role) VALUES (:user,:role)"),
                    {"user": user, "role": grant},
                )
    print(json.dumps(result))


if __name__ == "__main__":
    seed()
