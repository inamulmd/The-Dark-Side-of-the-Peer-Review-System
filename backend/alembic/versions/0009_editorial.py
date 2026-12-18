"""Separate anonymous evidence, decisions and immutable release packages."""

from alembic import op

revision = "0009_editorial"
down_revision = "0008_analysis"


def mode_guard(old: str, new: str) -> None:
    # Keep the exact Phase 7 capacity and eligibility checks, changing only their mode gate.
    for fn in ("lock_review_capacity(uuid,uuid)", "eligibility_mark(uuid,uuid)"):
        op.execute(f"""DO $update$
        DECLARE src text:=pg_get_functiondef('{fn}'::regprocedure);
        BEGIN
            IF position($old${old}$old$ in src)=0 THEN RAISE EXCEPTION 'Missing mode guard'; END IF;
            EXECUTE replace(src,$old${old}$old$,$new${new}$new$);
        END $update$;""")


def limits(up: bool) -> None:
    modes = ",'open'" if up else ""
    states = ",'Accepted','Rejected','Archived'" if up else ""
    kinds = (
        ",'decision_released','review_received','review_invalidated','revision_submitted','paper_assigned','copy_approved'"
        if up
        else ""
    )
    op.execute(f"""
    ALTER TABLE manuscripts DROP CONSTRAINT manuscripts_mode_check,
      DROP CONSTRAINT manuscripts_state_check,
      ADD CONSTRAINT manuscripts_mode_check CHECK(mode IN ('single_blind','double_blind'{modes})),
      ADD CONSTRAINT manuscripts_state_check CHECK(state IN
      ('Draft','Submitted','Screening','Processing','Failed','Extracted','Withdrawn','RevisionRequested'{states}));
    ALTER TABLE notifications DROP CONSTRAINT notifications_kind_check,
      ADD CONSTRAINT notifications_kind_check CHECK(kind IN
      ('access_granted','password_changed','review_invited','review_changed'{kinds}));
    """)


OLD = "m.mode='single_blind'"
NEW = "editorial_ready(v.id,m.mode)"


def upgrade() -> None:
    limits(True)
    op.execute("""
    ALTER TABLE review_offers ADD COLUMN mode text NOT NULL DEFAULT 'single_blind';
    CREATE TABLE blind_copies(
      version_id uuid PRIMARY KEY REFERENCES versions,id uuid UNIQUE NOT NULL DEFAULT gen_random_uuid(),
      content bytea NOT NULL, sections jsonb NOT NULL, summary text NOT NULL,
      sha256 text NOT NULL CHECK(sha256=encode(sha256(content),'hex')),
      editor uuid NOT NULL REFERENCES users,approved_at timestamptz NOT NULL DEFAULT now());
    CREATE TABLE editor_decisions(
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(), version_id uuid NOT NULL REFERENCES versions,
      editor uuid NOT NULL REFERENCES users, package jsonb NOT NULL, review_set text NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now(), cancelled_at timestamptz);
    CREATE UNIQUE INDEX current_decision ON editor_decisions(version_id) WHERE cancelled_at IS NULL;
    CREATE TABLE releases(
      version_id uuid PRIMARY KEY REFERENCES versions, decision_id uuid UNIQUE NOT NULL REFERENCES editor_decisions,
      package jsonb NOT NULL, released_at timestamptz NOT NULL DEFAULT now());
    """)
    for table in ("blind_copies", "editor_decisions", "releases"):
        op.execute(f"""
        ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
        ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
        CREATE POLICY editor_access ON {table} USING(acting_role()='editor' AND
          EXISTS(SELECT FROM versions WHERE id=version_id));
        GRANT SELECT,INSERT ON {table} TO peerlens_api;
        """)
    op.execute("""
    GRANT UPDATE(cancelled_at) ON editor_decisions TO peerlens_api;
    CREATE POLICY author_package ON releases FOR SELECT USING(acting_role()='author'
        AND EXISTS(SELECT FROM versions WHERE id=version_id));
    CREATE FUNCTION editorial_ready(target uuid,blind text) RETURNS boolean
      LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      SELECT (blind IN ('single_blind','open') OR (blind='double_blind' AND EXISTS(
        SELECT FROM blind_copies WHERE version_id=target)))
        AND NOT EXISTS(SELECT FROM editor_decisions WHERE version_id=target AND cancelled_at IS NULL)
        AND NOT EXISTS(SELECT FROM versions v JOIN versions newer ON newer.paper=v.paper
          AND newer.number>v.number WHERE v.id=target)
      $$;
    REVOKE ALL ON FUNCTION editorial_ready(uuid,text) FROM PUBLIC;
    CREATE FUNCTION decision_pending(target uuid) RETURNS boolean LANGUAGE sql STABLE
      SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      SELECT EXISTS(SELECT FROM editor_decisions d JOIN versions v ON v.id=d.version_id
        JOIN manuscripts m ON m.id=v.paper WHERE v.id=target AND d.cancelled_at IS NULL
        AND m.owner_id=principal() AND NOT EXISTS(SELECT FROM releases WHERE version_id=v.id)) $$;
    REVOKE ALL ON FUNCTION decision_pending(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION decision_pending(uuid) TO peerlens_api;
    ALTER FUNCTION reviewer_pdf(uuid,text) RENAME TO original_pdf;
    ALTER FUNCTION review_source(uuid,text) RENAME TO original_source;
    REVOKE EXECUTE ON FUNCTION original_pdf(uuid,text),original_source(uuid,text) FROM peerlens_api;
    CREATE FUNCTION reviewer_pdf(target uuid,current_policy text) RETURNS TABLE(id uuid,content bytea)
      LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      SELECT CASE WHEN m.mode='double_blind' THEN b.id ELSE d.id END,
             CASE WHEN m.mode='double_blind' THEN b.content ELSE d.content END
      FROM original_pdf(target,current_policy) d JOIN versions v ON v.id=target
      JOIN manuscripts m ON m.id=v.paper LEFT JOIN blind_copies b ON b.version_id=v.id
      WHERE m.mode<>'double_blind' OR b.id IS NOT NULL $$;
    CREATE FUNCTION review_source(ticket uuid,current_policy text)
      RETURNS TABLE(paper uuid, version_id uuid, document_id uuid, sha256 text, sections jsonb)
      LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      SELECT s.paper,s.version_id,
        CASE WHEN m.mode='double_blind' THEN b.id ELSE s.document_id END,
        CASE WHEN m.mode='double_blind' THEN b.sha256 ELSE s.sha256 END,
        CASE WHEN m.mode='double_blind' THEN b.sections ELSE s.sections END
      FROM original_source(ticket,current_policy) s JOIN manuscripts m ON m.id=s.paper
      LEFT JOIN blind_copies b ON b.version_id=s.version_id
      WHERE m.mode<>'double_blind' OR b.id IS NOT NULL $$;
    REVOKE ALL ON FUNCTION reviewer_pdf(uuid,text),review_source(uuid,text) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION reviewer_pdf(uuid,text),review_source(uuid,text) TO peerlens_api;

    CREATE FUNCTION editorial_notice() RETURNS trigger LANGUAGE plpgsql
      SECURITY DEFINER SET search_path=pg_catalog,public AS $$
    DECLARE recipient uuid;
    BEGIN
      IF TG_TABLE_NAME='review_offers' THEN
        SELECT m.editor_id INTO recipient FROM versions v JOIN manuscripts m ON m.id=v.paper WHERE v.id=NEW.version_id;
        IF NEW.state='completed' OR (NEW.state='conflict' AND OLD.state='completed') THEN
          INSERT INTO notifications(account,role,kind) VALUES(recipient,'editor',
            CASE WHEN NEW.state='completed' THEN 'review_received' ELSE 'review_invalidated' END);
        END IF;
      ELSIF NEW.editor_id IS NOT NULL AND
        (NEW.editor_id IS DISTINCT FROM OLD.editor_id OR (OLD.state='Draft' AND NEW.state='Submitted')) THEN
        INSERT INTO notifications(account,role,kind) VALUES(NEW.editor_id,'editor',
          CASE WHEN NEW.editor_id IS DISTINCT FROM OLD.editor_id THEN 'paper_assigned' ELSE 'revision_submitted' END);
      END IF;
      RETURN NULL;
    END $$;
    CREATE TRIGGER editor_review_notice AFTER UPDATE OF state ON review_offers
      FOR EACH ROW EXECUTE FUNCTION editorial_notice();
    CREATE TRIGGER editor_case_notice AFTER UPDATE ON manuscripts FOR EACH ROW EXECUTE FUNCTION editorial_notice();
    CREATE FUNCTION editorial_usage(target uuid) RETURNS bigint LANGUAGE sql STABLE
      SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      SELECT count(*) FROM review_jobs j JOIN review_offers o ON o.id=j.assignment_id
      JOIN versions v ON v.id=o.version_id JOIN manuscripts m ON m.id=v.paper
      WHERE v.id=target AND m.editor_id=principal() AND acting_role()='editor' AND o.state='completed'
        AND m.state NOT IN ('Draft','Withdrawn') AND j.status='succeeded' $$;
    REVOKE ALL ON FUNCTION editorial_usage(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION editorial_usage(uuid) TO peerlens_api;
    """)
    mode_guard(OLD, NEW)


def downgrade() -> None:
    mode_guard(NEW, OLD)
    op.execute("""
    DROP TRIGGER editor_review_notice ON review_offers;
    DROP FUNCTION IF EXISTS decision_pending(uuid);
    DROP TRIGGER editor_case_notice ON manuscripts;
    DROP FUNCTION editorial_notice(),editorial_usage(uuid),editorial_ready(uuid,text),reviewer_pdf(uuid,text),review_source(uuid,text);
    ALTER FUNCTION original_pdf(uuid,text) RENAME TO reviewer_pdf;
    ALTER FUNCTION original_source(uuid,text) RENAME TO review_source;
    GRANT EXECUTE ON FUNCTION reviewer_pdf(uuid,text),review_source(uuid,text) TO peerlens_api;
    DROP TABLE releases,editor_decisions,blind_copies;
    ALTER TABLE review_offers DROP COLUMN mode;
    DELETE FROM notifications WHERE kind NOT IN ('access_granted','password_changed','review_invited','review_changed');
    """)
    limits(False)
