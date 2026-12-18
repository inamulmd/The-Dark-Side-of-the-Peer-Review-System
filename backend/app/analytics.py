"""Latest visible round per assigned paper. Filters precede aggregation and pagination."""

from collections import Counter
from datetime import date
from statistics import mean

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy import text

from app.ai.rag import Data
from app.db import audit
from app.manuscripts import require
from app.security import DB, Actor

router = APIRouter(tags=["Editorial analytics"])


@router.get("/editor/analytics")
def analytics(
    conn: DB,
    user: Actor,
    response: Response,
    q: str = Query("", max_length=500),
    start: date | None = None,
    end: date | None = None,
    state: str | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=50),
    download: bool = False,
) -> Data:
    require(user, "editor")
    if start and end and start > end:
        raise HTTPException(422, "Choose a start date before the end date.")
    rows = conn.execute(
        text("""
    WITH cases AS (
      SELECT DISTINCT ON (m.id) m.id,m.state,v.id AS vid,v.number,v.submitted_at,
        v.metadata->>'title' title,v.metadata->'domain_ids' domains
        FROM manuscripts m JOIN versions v ON v.paper=m.id
        ORDER BY m.id,v.number DESC
    )
    SELECT c.id,c.title,c.number,c.state,c.submitted_at,
      ARRAY(SELECT d.name FROM domains d WHERE c.domains @> jsonb_build_array(d.id)) AS subjects,
      o.pending,o.active,o.overdue,o.completed,o.hours,o.workload,o.conflicts,
      editorial_usage(c.vid) suggestions,
      (SELECT status FROM semantic_jobs WHERE version_id=c.vid ORDER BY created_at DESC LIMIT 1) AS indexing,
      EXISTS(SELECT FROM editor_decisions WHERE version_id=c.vid AND cancelled_at IS NULL) AS recorded,
      EXISTS(SELECT FROM conflict_decisions WHERE version_id=c.vid AND result='confirm') AS confirmed,
      coalesce((SELECT (result->>'pairs')::int FROM similarity_reports s WHERE s.version_id=c.vid
        AND NOT EXISTS(SELECT FROM comparison_sources x WHERE x.version_id=c.vid
        AND greatest(x.revoked_at,x.created_at)>s.created_at)
        ORDER BY created_at DESC LIMIT 1),0) AS matches,
      EXISTS(SELECT FROM review_scores rs JOIN reviews r ON r.id=rs.review_id
        JOIN review_offers ro ON ro.id=r.assignment_id WHERE ro.version_id=c.vid
        AND r.attested AND r.invalidated_at IS NULL GROUP BY rs.criterion
        HAVING max(rs.value)-min(rs.value)>=2 OR
        (bool_or(r.recommendation='accept') AND bool_or(r.recommendation='reject'))) AS disagreement
    FROM cases c
    CROSS JOIN LATERAL (
      SELECT count(*) FILTER(WHERE state='pending' AND expires>now()) pending,
        count(*) FILTER(WHERE state='accepted') active,
        count(*) FILTER(WHERE state='accepted' AND deadline<now()) overdue,
        count(DISTINCT reviewer) FILTER(WHERE state='completed') completed,
        count(*) FILTER(WHERE state='conflict') conflicts,
        array_agg(reviewer_name || ' · ' || left(reviewer::text,8)) FILTER(WHERE state='accepted') workload,
        array_agg(extract(epoch from updated_at-accepted_at)/3600) FILTER(WHERE state='completed') hours
      FROM review_offers WHERE version_id=c.vid
    ) o WHERE position(lower(:q) in lower(c.title))>0 AND c.state=coalesce(:state,c.state)
      AND (c.submitted_at AT TIME ZONE 'UTC')::date BETWEEN coalesce(CAST(:start AS date),'-infinity'::date)
      AND coalesce(CAST(:end AS date),'infinity'::date)
    ORDER BY c.submitted_at DESC,c.id
    """),
        dict(q=q, start=start, end=end, state=state),
    ).mappings()
    items = []
    counts = dict.fromkeys(
        [
            "new submissions",
            "under review",
            "pending invitations",
            "accepted assignments",
            "overdue",
            "completed reviews",
            "revisions requested",
            "awaiting decision",
            "awaiting release",
            "conflict flags",
            "similarity flags",
            "review differences",
            "AI suggestions",
        ],
        0,
    )
    workload: Counter[str] = Counter()
    domains: Counter[str] = Counter()
    months: Counter[str] = Counter()
    indexing: Counter[str] = Counter()
    hours: list[float] = []
    for raw in rows:
        r = dict(raw)
        hours.extend(float(h) for h in r.pop("hours") or [])
        workload.update(r.pop("workload") or [])
        domains.update(r["subjects"])
        months[r["submitted_at"].strftime("%Y-%m")] += 1
        indexing[r["indexing"] or "Not indexed"] += 1
        counts["new submissions"] += r["state"] == "Submitted"
        counts["under review"] += r["active"] > 0
        counts["pending invitations"] += r["pending"]
        counts["accepted assignments"] += r["active"]
        counts["overdue"] += r["overdue"]
        counts["completed reviews"] += r["completed"]
        counts["revisions requested"] += r["state"] == "RevisionRequested"
        counts["awaiting decision"] += (
            r["state"] == "Extracted"
            and not r["recorded"]
            and r["completed"] >= 2
            and not r["pending"]
            and not r["active"]
        )
        counts["awaiting release"] += r["recorded"] and r["state"] == "Extracted"
        counts["conflict flags"] += r["confirmed"] or r["conflicts"] > 0
        counts["similarity flags"] += r["matches"] > 0
        counts["review differences"] += r["disagreement"]
        counts["AI suggestions"] += r["suggestions"]
        items.append(r)
    if download:
        response.headers["Content-Disposition"] = 'attachment; filename="editorial-report.json"'
        audit(conn, user.id, "editorial_report_downloaded")
    return dict(
        total=len(items),
        counts=counts,
        hours=round(mean(hours), 2) if hours else None,
        charts={
            "Monthly submissions": dict(sorted(months.items())),
            "Research domains": domains,
            "Active workload": workload,
            "Indexing status": indexing,
        },
        items=items if download else items[offset : offset + limit],
    )
