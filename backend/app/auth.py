import smtplib
from email.message import EmailMessage
from typing import Any
from uuid import UUID

from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import Connection, text

from app.accounts import notify, profile, roles
from app.config import settings
from app.db import audit
from app.schemas import Address, Login, Registration, Reset, Switch, Token
from app.security import (
    COOKIE,
    DB,
    Actor,
    IdentityDB,
    digest,
    dummy_hash,
    hasher,
    issue,
    start_session,
    throttle,
)

router = APIRouter(prefix="/auth", tags=["Identity"])
receipt = {"message": "If eligible, a link will arrive in the local inbox."}


def send_link(email: str, kind: str, token: str) -> None:
    message = EmailMessage()
    message["From"] = "PeerLens <accounts@peerlens.local>"
    message["To"] = email
    message["Subject"] = (
        "Verify your PeerLens account" if kind == "verify" else "Reset your PeerLens password"
    )
    message.set_content(
        f"{message['Subject']}\n\n{settings().origin}/{kind}#{token}\n\nThis single-use link expires in 30 minutes."
    )
    try:
        with smtplib.SMTP("127.0.0.1", settings().mail_port, timeout=5) as client:
            client.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise HTTPException(503, "Local inbox unavailable. Try again shortly.") from exc


@router.post("/register", status_code=202)
def register(body: Registration, request: Request, conn: IdentityDB) -> dict[str, str]:
    throttle(request, "register", body.email)
    if not body.display_name.strip():
        raise HTTPException(422, "Enter your name.")
    password_hash = hasher.hash(body.password.get_secret_value())
    account = conn.scalar(
        text("""
      INSERT INTO users(email,display_name,password_hash) VALUES (:email,:name,:hash)
      ON CONFLICT(email) DO NOTHING RETURNING id
    """),
        {"email": body.email, "name": body.display_name.strip(), "hash": password_hash},
    )
    if account:
        conn.execute(
            text("INSERT INTO user_roles(account,role) VALUES (:id,'author')"), {"id": account}
        )
        audit(conn, account, "registered")
    else:
        account = conn.scalar(
            text("SELECT id FROM users WHERE email=:email AND status='pending' FOR UPDATE"),
            {"email": body.email},
        )
    if account:
        # Confirming an address must never activate a password chosen by another registrant.
        conn.execute(
            text("DELETE FROM credentials WHERE account=:id AND purpose='verify'"), {"id": account}
        )
        conn.execute(
            text(
                "UPDATE users SET password_hash=:hash,display_name=:name WHERE id=:id AND status='pending'"
            ),
            {"id": account, "hash": password_hash, "name": body.display_name.strip()},
        )
        send_link(body.email, "verify", issue(conn, account, "verify"))
    return receipt


def consume(conn: Connection, raw: str, purpose: str) -> UUID:
    token_hash = digest(raw)
    row = conn.execute(
        text("""
        SELECT u.id FROM users u JOIN credentials c ON u.id=c.account
        WHERE c.digest=:hash AND c.purpose=:purpose AND c.expires>now() AND u.status=:state
        FOR UPDATE OF u
    """),
        {
            "hash": token_hash,
            "purpose": purpose,
            "state": "pending" if purpose == "verify" else "active",
        },
    ).first()
    if not row or not conn.scalar(
        text("DELETE FROM credentials WHERE digest=:hash RETURNING id"), {"hash": token_hash}
    ):
        raise HTTPException(422, "This link has expired or has already been used.")
    return UUID(str(row.id))


@router.post("/verify", status_code=204)
def verify(body: Token, request: Request, conn: IdentityDB) -> None:
    throttle(request, "verify")
    account = consume(conn, body.token.get_secret_value(), "verify")
    conn.execute(
        text("UPDATE users SET verified_at=now(),status='active',updated_at=now() WHERE id=:id"),
        {"id": account},
    )
    audit(conn, account, "verified")


@router.post("/forgot", status_code=202)
def forgot(body: Address, request: Request, conn: IdentityDB) -> dict[str, str]:
    throttle(request, "forgot", body.email)
    account = conn.scalar(
        text("SELECT id FROM users WHERE email=:email AND status='active' FOR UPDATE"),
        {"email": body.email},
    )
    if account:
        conn.execute(
            text("DELETE FROM credentials WHERE account=:id AND purpose='reset'"), {"id": account}
        )
        send_link(body.email, "reset", issue(conn, account, "reset"))
    return receipt


@router.post("/reset", status_code=204)
def reset(body: Reset, request: Request, conn: IdentityDB) -> None:
    throttle(request, "reset")
    account = consume(conn, body.token.get_secret_value(), "reset")
    conn.execute(
        text(
            "UPDATE users SET password_hash=:pw,updated_at=now(),revision=revision+1 WHERE id=:id"
        ),
        {"id": account, "pw": hasher.hash(body.new_password.get_secret_value())},
    )
    conn.execute(text("DELETE FROM credentials WHERE account=:id"), {"id": account})
    notify(conn, account, "password_changed")
    audit(conn, account, "password_changed")


@router.post("/login")
def login(body: Login, request: Request, response: Response, conn: IdentityDB) -> dict[str, Any]:
    throttle(request, "login", body.email)
    row = conn.execute(
        text("SELECT id,password_hash,status FROM users WHERE email=:email FOR UPDATE"),
        {"email": body.email},
    ).first()
    try:
        hasher.verify(row.password_hash if row else dummy_hash, body.password.get_secret_value())
    except VerifyMismatchError:
        row = None
    if not row or row.status != "active":
        raise HTTPException(401, "Check your credentials and verify your email before signing in.")
    old = request.cookies.get(COOKIE)
    if old:
        conn.execute(
            text("DELETE FROM credentials WHERE digest=:hash AND purpose='session'"),
            {"hash": digest(old)},
        )
    user = start_session(conn, response, row.id, "author")
    audit(conn, user.id, "signed_in")
    return profile(conn, user, response)


@router.get("/me")
def me(conn: DB, user: Actor, response: Response) -> dict[str, Any]:
    return profile(conn, user, response)


@router.post("/logout", status_code=204)
def logout(conn: DB, user: Actor, response: Response) -> None:
    conn.execute(text("DELETE FROM credentials WHERE digest=:hash"), {"hash": digest(user.token)})
    response.delete_cookie(COOKIE, path="/")
    audit(conn, user.id, "signed_out")


def rotate(conn: Connection, user: Actor, response: Response, role: str) -> dict[str, Any]:
    if role not in roles(conn, user.id):
        raise HTTPException(403, "This role has not been granted.")
    if not conn.scalar(
        text("DELETE FROM credentials WHERE digest=:hash RETURNING id"),
        {"hash": digest(user.token)},
    ):
        raise HTTPException(401, "Sign in again.")
    new = start_session(conn, response, user.id, role)
    audit(conn, user.id, "session_rotated", detail=role)
    return profile(conn, new, response)


@router.post("/role")
def switch(body: Switch, conn: DB, user: Actor, response: Response) -> dict[str, Any]:
    return rotate(conn, user, response, body.role)


@router.post("/refresh")
def refresh(conn: DB, user: Actor, response: Response) -> dict[str, Any]:
    return rotate(conn, user, response, user.role)
