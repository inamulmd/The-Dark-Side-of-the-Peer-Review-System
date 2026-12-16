import hashlib
import secrets
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import timedelta
from typing import Annotated
from uuid import UUID

from argon2 import PasswordHasher
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import Connection, text

from app.config import settings
from app.db import bind_actor, transaction

COOKIE = "peerlens_session"
hasher = PasswordHasher(time_cost=3, memory_cost=32768, parallelism=1)
dummy_hash = hasher.hash(secrets.token_urlsafe())


def digest(value: str) -> bytes:
    return hashlib.sha256(value.encode()).digest()


def database() -> Iterator[Connection]:
    with transaction() as conn:
        yield conn


DB = Annotated[Connection, Depends(database, scope="function")]


def authenticating(conn: DB) -> Connection:
    # Only the identity repository may enter this context, before resolving a session.
    conn.execute(text("SELECT set_config('app.role','authentication',true)"))
    return conn


IdentityDB = Annotated[Connection, Depends(authenticating)]


@dataclass(frozen=True)
class Principal:
    id: UUID
    role: str
    token: str

    @property
    def csrf(self) -> str:
        return digest("csrf:" + self.token).hex()


def require_session(request: Request, conn: IdentityDB) -> Principal:
    token = request.cookies.get(COOKIE, "")
    row = conn.execute(
        text("""
      SELECT c.account, c.active_role FROM credentials c
      JOIN users u ON c.account=u.id
      JOIN user_roles r ON r.account=c.account AND r.role=c.active_role
      WHERE c.digest=:digest AND c.purpose='session' AND c.expires>now() AND u.status='active'
      FOR UPDATE OF u
    """),
        {"digest": digest(token)},
    ).first()
    # A revocation may have committed while the first SELECT waited on the user lock.
    if not row or not conn.scalar(
        text("SELECT 1 FROM credentials WHERE digest=:hash AND expires>clock_timestamp()"),
        {"hash": digest(token)},
    ):
        raise HTTPException(401, "Sign in to continue.")
    user = Principal(row.account, row.active_role, token)
    if request.method not in {"GET", "HEAD"} and not secrets.compare_digest(
        request.headers.get("x-csrf-token", "").encode(), user.csrf.encode()
    ):
        raise HTTPException(403, "Refresh the page and try again.")
    bind_actor(conn, user.id, user.role)
    return user


Actor = Annotated[Principal, Depends(require_session)]


def require_admin(user: Actor) -> Principal:
    if user.role != "admin":
        raise HTTPException(403, "Administrator access required.")
    return user


Admin = Annotated[Principal, Depends(require_admin)]


def issue(conn: Connection, account: UUID, purpose: str, role: str | None = None) -> str:
    token = secrets.token_urlsafe(32)
    lifetime = timedelta(hours=settings().session_hours) if role else timedelta(minutes=30)
    conn.execute(
        text("""
      INSERT INTO credentials(account,digest,purpose,active_role,expires)
      VALUES (:id,:hash,:purpose,:role,now()+:lifetime)
    """),
        {
            "id": account,
            "hash": digest(token),
            "purpose": purpose,
            "role": role,
            "lifetime": lifetime,
        },
    )
    return token


def start_session(conn: Connection, response: Response, account: UUID, role: str) -> Principal:
    token = issue(conn, account, "session", role)
    response.set_cookie(
        COOKIE,
        token,
        max_age=settings().session_hours * 3600,
        httponly=True,
        samesite="lax",
        path="/",
    )
    bind_actor(conn, account, role)
    return Principal(account, role, token)


def throttle(request: Request, purpose: str, email: str = "") -> None:
    # Commit counters separately so authentication errors cannot roll them back.
    ip = request.client.host if request.client else "unknown"
    window = 3600 if purpose == "forgot" else 60
    budgets = [(ip, 60), (ip + "|" + email, 5)] if email else [(ip, 15)]
    if purpose == "forgot":
        budgets.append(("account|" + email, 3))
    blocked = False
    with transaction() as conn:
        conn.execute(text("DELETE FROM limits WHERE until_at<=now()"))
        for key, threshold in budgets:
            hits = conn.scalar(
                text("""
              INSERT INTO limits(bucket,hits,until_at) VALUES (:key,1,now()+:duration)
              ON CONFLICT(bucket) DO UPDATE SET hits=limits.hits+1 RETURNING hits
            """),
                {"key": digest(purpose + "|" + key).hex(), "duration": timedelta(seconds=window)},
            )
            blocked |= int(hits or 0) > threshold
    if blocked:
        raise HTTPException(
            429, "Too many attempts. Try again later.", headers={"Retry-After": str(window)}
        )
