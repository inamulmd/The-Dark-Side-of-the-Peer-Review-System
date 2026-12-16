from typing import Any
from uuid import UUID

from fastapi import HTTPException, Response
from sqlalchemy import Connection, text

from app.security import Principal


def roles(conn: Connection, account: UUID) -> list[str]:
    return list(
        conn.scalars(
            text("SELECT role FROM user_roles WHERE account=:id ORDER BY role"), {"id": account}
        )
    )


def profile(conn: Connection, user: Principal, response: Response) -> dict[str, Any]:
    data = dict(
        conn.execute(
            text("""
        SELECT id,display_name,email,revision,verified_at IS NOT NULL AS verified,
          coalesce((SELECT bio FROM profiles WHERE account=users.id),'') AS bio
        FROM users WHERE id=:id
    """),
            {"id": user.id},
        )
        .mappings()
        .one()
    )
    data["affiliations"] = [
        dict(item)
        for item in conn.execute(
            text("""
        SELECT i.name,a.starts,a.ends FROM affiliations a JOIN institutions i ON a.institution=i.id
        WHERE account=principal() ORDER BY starts DESC,i.name
    """)
        ).mappings()
    ]
    data["domain_ids"] = list(
        conn.scalars(text("SELECT domain FROM interests WHERE account=principal() ORDER BY domain"))
    )
    data.update(roles=roles(conn, user.id), active_role=user.role, csrf=user.csrf)
    response.headers["ETag"] = f'"{data["revision"]}"'
    return data


def check_revision(expected: str | None, actual: int) -> None:
    if not expected:
        raise HTTPException(428, "Missing record revision.")
    if expected != f'"{actual}"':
        raise HTTPException(412, "This record has changed. Reload before saving.")


def notify(conn: Connection, account: UUID, kind: str, role: str | None = None) -> None:
    conn.execute(
        text("""
      INSERT INTO notifications(account,role,kind)
      SELECT account,role,:kind FROM user_roles
      WHERE account=:id AND (CAST(:role AS text) IS NULL OR role=:role)
    """),
        {"id": account, "role": role, "kind": kind},
    )
