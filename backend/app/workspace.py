from typing import Any
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Query, Response
from sqlalchemy import text

from app.accounts import check_revision, notify, profile, roles
from app.db import audit
from app.schemas import Grants, NoticeUpdate, Profile
from app.security import DB, Actor, Admin

router = APIRouter(tags=["Workspace"])


@router.patch("/profile")
def update_profile(
    body: Profile, user: Actor, conn: DB, response: Response, if_match: str | None = Header(None)
) -> dict[str, Any]:
    revision = conn.scalar(text("SELECT revision FROM users WHERE id=principal()"))
    check_revision(if_match, int(revision or 0))
    name = body.display_name.strip() if body.display_name is not None else None
    if name == "":
        raise HTTPException(422, "Enter your name.")
    conn.execute(
        text("""
        UPDATE users SET display_name=coalesce(:name,display_name),
        revision=revision+1,updated_at=now() WHERE id=principal()
    """),
        {"name": name},
    )
    if body.bio is not None:
        conn.execute(
            text("""
          INSERT INTO profiles(account,bio) VALUES (principal(),:bio)
          ON CONFLICT(account) DO UPDATE SET bio=excluded.bio
        """),
            {"bio": body.bio.strip()},
        )
    if body.affiliations is not None:
        conn.execute(text("DELETE FROM affiliations WHERE account=principal()"))
        for entry in body.affiliations:
            inst = entry.name.strip()
            conn.execute(
                text("INSERT INTO institutions(name) VALUES (:name) ON CONFLICT DO NOTHING"),
                {"name": inst},
            )
            conn.execute(
                text("""
              INSERT INTO affiliations(account,institution,starts,ends)
              SELECT principal(),id,:starts,:ends FROM institutions WHERE lower(name)=lower(:name)
            """),
                {"starts": entry.starts, "ends": entry.ends, "name": inst},
            )
    if body.domain_ids is not None:
        conn.execute(text("DELETE FROM interests WHERE account=principal()"))
        for domain in body.domain_ids:
            if not conn.scalar(
                text("""
                INSERT INTO interests(account,domain)
                SELECT principal(),id FROM domains WHERE id=:id AND active RETURNING domain
            """),
                {"id": domain},
            ):
                raise HTTPException(422, "Select an active research domain.")
    audit(conn, user.id, "profile_saved")
    return profile(conn, user, response)


@router.get("/domains")
def domains(conn: DB, user: Actor) -> dict[str, Any]:
    rows = conn.execute(
        text("SELECT id,name,active FROM domains WHERE active ORDER BY name")
    ).mappings()
    return {"items": [dict(row) for row in rows], "next_cursor": None}


@router.get("/dashboard")
def dashboard(conn: DB, user: Actor) -> dict[str, Any]:
    counts = dict(
        conn.execute(
            text("""
      SELECT (SELECT count(*) FROM affiliations WHERE account=principal()) AS institutions,
             (SELECT count(*) FROM interests WHERE account=principal()) AS domains,
             (SELECT count(*) FROM notifications WHERE read_at IS NULL) AS unread,
             (SELECT count(*) FROM credentials WHERE account=principal() AND purpose='session'
               AND expires>now()) AS sessions
    """)
        )
        .mappings()
        .one()
    )
    if user.role in ("author", "editor"):
        counts["manuscripts"] = conn.scalar(text("SELECT count(*) FROM manuscripts"))
    if user.role == "admin":
        counts["active_users"] = conn.scalar(
            text("SELECT count(*) FROM users WHERE status='active'")
        )
    return {"role": user.role, "counts": counts}


@router.get("/notifications")
def notifications(
    conn: DB, user: Actor, cursor: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)
) -> dict[str, Any]:
    rows = (
        conn.execute(
            text("""
       SELECT id,kind,created_at,read_at FROM notifications
       ORDER BY created_at DESC,id DESC LIMIT :limit OFFSET :offset
    """),
            {"limit": limit + 1, "offset": cursor},
        )
        .mappings()
        .all()
    )
    return {
        "items": [dict(row) for row in rows[:limit]],
        "next_cursor": cursor + limit if len(rows) > limit else None,
    }


@router.patch("/notifications/{notice_id}", status_code=204)
def mark(notice_id: UUID, body: NoticeUpdate, conn: DB, user: Actor) -> None:
    if not conn.scalar(
        text("""
       UPDATE notifications SET read_at=CASE WHEN :seen THEN coalesce(read_at,now()) ELSE NULL END
       WHERE id=:id AND account=principal() AND role=acting_role() RETURNING id
    """),
        {"seen": body.read, "id": notice_id},
    ):
        raise HTTPException(404, "Notice not found.")


@router.get("/admin/users")
def directory(
    conn: DB,
    admin: Admin,
    q: str = Query("", max_length=100),
    cursor: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
) -> dict[str, Any]:
    rows = (
        conn.execute(
            text("""
        SELECT u.id,u.display_name,u.email,u.status,u.revision,
               array_agg(r.role ORDER BY r.role) AS roles
        FROM users u JOIN user_roles r ON r.account=u.id
        WHERE strpos(lower(u.display_name||' '||u.email),lower(:term))>0
        GROUP BY u.id ORDER BY u.created_at DESC,u.id DESC LIMIT :limit OFFSET :offset
    """),
            {"term": q, "limit": limit + 1, "offset": cursor},
        )
        .mappings()
        .all()
    )
    return {
        "items": [dict(row) for row in rows[:limit]],
        "next_cursor": cursor + limit if len(rows) > limit else None,
    }


@router.patch("/admin/users/{account}")
def set_grants(
    account: UUID, body: Grants, conn: DB, admin: Admin, if_match: str | None = Header(None)
) -> dict[str, Any]:
    if admin.id == account:
        raise HTTPException(403, "Another administrator must change your access.")
    if "author" not in body.roles:
        raise HTTPException(422, "Author is the base role.")
    target = conn.execute(
        text("SELECT status,revision FROM users WHERE id=:id FOR UPDATE"), {"id": account}
    ).first()
    if not target:
        raise HTTPException(404, "Account not found.")
    if target.status == "pending":
        raise HTTPException(409, "Email verification is still pending.")
    check_revision(if_match, target.revision)
    before = set(roles(conn, account))
    for role in before - body.roles:
        conn.execute(
            text("DELETE FROM user_roles WHERE account=:id AND role=:role"),
            {"id": account, "role": role},
        )
    for role in body.roles - before:
        conn.execute(
            text("INSERT INTO user_roles(account,role,grantor) VALUES (:id,:role,principal())"),
            {"id": account, "role": role},
        )
        notify(conn, account, "access_granted", role)
    conn.execute(
        text("UPDATE users SET status=:s,revision=revision+1,updated_at=now() WHERE id=:id"),
        {"id": account, "s": body.status},
    )
    conn.execute(text("SELECT revoke_for(:id)"), {"id": account})
    audit(
        conn, admin.id, "access_changed", account, body.status + " " + ",".join(sorted(body.roles))
    )
    return {
        "id": account,
        "roles": sorted(body.roles),
        "status": body.status,
        "revision": target.revision + 1,
    }


@router.get("/admin/audit")
def events(
    conn: DB, admin: Admin, cursor: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)
) -> dict[str, Any]:
    rows = (
        conn.execute(
            text("""
      SELECT id,created_at,action,actor,subject,detail FROM audit
      ORDER BY created_at DESC,id DESC LIMIT :limit OFFSET :offset
    """),
            {"limit": limit + 1, "offset": cursor},
        )
        .mappings()
        .all()
    )
    audit(conn, admin.id, "audit_viewed")
    return {
        "items": [dict(row) for row in rows[:limit]],
        "next_cursor": cursor + limit if len(rows) > limit else None,
    }
