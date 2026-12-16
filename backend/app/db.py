from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from uuid import UUID

from sqlalchemy import Connection, Engine, create_engine, text

from app.config import settings


@lru_cache
def engine() -> Engine:
    return create_engine(settings().url(), pool_pre_ping=True, hide_parameters=True)


@contextmanager
def transaction() -> Iterator[Connection]:
    with engine().begin() as conn:
        yield conn


def bind_actor(conn: Connection, account: UUID, role: str) -> None:
    conn.execute(
        text("SELECT set_config('app.account',:id,true),set_config('app.role',:role,true)"),
        {"id": str(account), "role": role},
    )


def audit(
    conn: Connection,
    actor: UUID | None,
    action: str,
    subject: UUID | None = None,
    detail: str | None = None,
) -> None:
    conn.execute(
        text("""
      INSERT INTO audit(actor,action,subject,detail) VALUES (:actor,:action,:subject,:detail)
    """),
        {"actor": actor, "action": action, "subject": subject or actor, "detail": detail},
    )
