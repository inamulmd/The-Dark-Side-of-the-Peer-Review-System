"""Private manuscripts, append-only evidence, and leased PDF jobs."""

from alembic import op

revision = "0003_manuscripts"
down_revision = "0002_identity_scope"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE manuscripts (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        owner_id uuid NOT NULL REFERENCES users,
        editor_id uuid REFERENCES users,
        state text NOT NULL DEFAULT 'Draft' CHECK (state IN
          ('Draft','Submitted','Screening','Processing','Failed','Extracted','Withdrawn')),
        mode text CHECK (mode IN ('single_blind','double_blind')),
        revision int NOT NULL DEFAULT 1,
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now(),
        CHECK (editor_id <> owner_id)
    );
    CREATE INDEX papers_by_owner ON manuscripts(owner_id, updated_at DESC);
    CREATE INDEX papers_by_editor ON manuscripts(editor_id, state);
    CREATE TABLE versions (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        paper uuid NOT NULL REFERENCES manuscripts,
        number int NOT NULL CHECK(number>0),
        metadata jsonb NOT NULL,
        submitted_at timestamptz,
        submitted_document uuid,
        CHECK((submitted_at IS NULL)=(submitted_document IS NULL)),
        UNIQUE(paper,number)
    );
    CREATE FUNCTION freeze_submission() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF OLD.submitted_at IS NOT NULL THEN
            RAISE EXCEPTION 'Submitted versions are immutable';
        END IF;
        RETURN NEW;
    END $$;
    CREATE TRIGGER immutable_version BEFORE UPDATE ON versions
        FOR EACH ROW EXECUTE FUNCTION freeze_submission();
    CREATE TABLE documents (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        version_id uuid NOT NULL REFERENCES versions,
        upload_number int NOT NULL CHECK(upload_number>0),
        sha256 text NOT NULL CHECK(length(sha256)=64),
        content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 20971520),
        pages int NOT NULL CHECK(pages BETWEEN 1 AND 50),
        created_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE(version_id,upload_number),
        UNIQUE(version_id,id),
        CHECK(sha256=encode(sha256(content),'hex'))
    );
    ALTER TABLE versions ADD FOREIGN KEY (id,submitted_document) REFERENCES documents(version_id,id);
    CREATE TABLE pdf_jobs (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        version_id uuid NOT NULL REFERENCES versions,
        document_id uuid REFERENCES documents,
        kind text NOT NULL CHECK(kind IN ('validate','extract')),
        status text NOT NULL DEFAULT 'queued' CHECK(status IN
           ('queued','running','succeeded','failed','cancelled')),
        attempts integer NOT NULL DEFAULT 0,
        lease_until timestamptz,
        pending bytea CHECK(octet_length(pending) BETWEEN 1 AND 20971520),
        checksum text NOT NULL,
        error_code text,
        created_at timestamptz NOT NULL DEFAULT now(),
        finished_at timestamptz,
        CHECK(pending IS NULL OR (kind='validate' AND status IN ('queued','running')))
    );
    CREATE UNIQUE INDEX one_active_parse ON pdf_jobs(version_id)
        WHERE status IN ('queued','running');
    CREATE INDEX ready_jobs ON pdf_jobs(created_at) WHERE status IN ('queued','running');
    CREATE INDEX version_jobs ON pdf_jobs(version_id,created_at DESC);
    CREATE TABLE extractions (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        job_id uuid UNIQUE NOT NULL REFERENCES pdf_jobs,
        version_id uuid NOT NULL UNIQUE REFERENCES versions,
        document_id uuid NOT NULL REFERENCES documents,
        sha256 text NOT NULL,
        method text NOT NULL DEFAULT 'pdfplumber-0.11.11/v1',
        evidence jsonb NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE corrections (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        version_id uuid NOT NULL REFERENCES extractions(version_id),
        actor uuid NOT NULL REFERENCES users,
        role text NOT NULL CHECK(role IN ('author','editor')),
        field text NOT NULL CHECK(field IN ('title','byline','abstract','keywords')),
        replacement text NOT NULL, reason text NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE manuscript_events (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        version_id uuid NOT NULL REFERENCES versions,
        kind text NOT NULL, role text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE INDEX version_events ON manuscript_events(version_id,id);
    CREATE FUNCTION parsing_pdf() RETURNS boolean LANGUAGE sql STABLE AS
        $$ SELECT principal() IS NULL AND acting_role()='pdf_worker' $$;

    ALTER TABLE manuscripts ENABLE ROW LEVEL SECURITY;
    ALTER TABLE manuscripts FORCE ROW LEVEL SECURITY;
    CREATE POLICY visible_papers ON manuscripts USING (
        (acting_role()='author' AND owner_id=principal()) OR
        (acting_role()='editor' AND editor_id=principal() AND state NOT IN ('Draft','Withdrawn'))
        OR parsing_pdf()
    );
    GRANT SELECT, INSERT ON manuscripts TO peerlens_api;
    GRANT UPDATE(state,mode,revision,updated_at) ON manuscripts TO peerlens_api;
    ALTER TABLE versions ENABLE ROW LEVEL SECURITY;
    ALTER TABLE versions FORCE ROW LEVEL SECURITY;
    CREATE POLICY visible_versions ON versions USING (
        EXISTS(SELECT FROM manuscripts m WHERE m.id=paper)
        AND (acting_role()<>'editor' OR submitted_at IS NOT NULL)
    );
    GRANT SELECT, INSERT ON versions TO peerlens_api;
    GRANT UPDATE(metadata,submitted_at,submitted_document) ON versions TO peerlens_api;
    GRANT UPDATE(status,attempts,lease_until,pending,error_code,finished_at,document_id)
        ON pdf_jobs TO peerlens_api;
    """)
    for table in ("documents", "pdf_jobs", "extractions", "corrections", "manuscript_events"):
        op.execute(f"""
        ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
        ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
        CREATE POLICY visible_evidence ON {table} USING (
            EXISTS(SELECT FROM versions v WHERE v.id=version_id)
        );
        GRANT SELECT, INSERT ON {table} TO peerlens_api;
        """)
    # Only the migration owner may cross manuscript scopes. Return opaque routing fields.
    op.execute("""
    CREATE POLICY frozen_only ON documents AS RESTRICTIVE USING (
      acting_role()<>'editor' OR EXISTS (
        SELECT FROM versions v WHERE v.id=documents.version_id AND v.submitted_document=documents.id
      )
    );
    CREATE POLICY extraction_only ON pdf_jobs AS RESTRICTIVE USING (
      acting_role()<>'editor' OR kind='extract'
    );
    CREATE FUNCTION routing_queue() RETURNS TABLE(
      id uuid,received timestamptz,editor_id uuid,state text,revision int)
      LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      SELECT m.id,v.submitted_at,m.editor_id,m.state,m.revision FROM manuscripts m
      JOIN versions v ON v.paper=m.id AND v.submitted_at IS NOT NULL
      WHERE acting_role()='admin' AND EXISTS(
        SELECT FROM user_roles WHERE account=principal() AND role='admin')
        AND m.state NOT IN ('Draft','Withdrawn')
      $$;
    CREATE FUNCTION assign_editor(target uuid, candidate uuid, expected int) RETURNS int
      LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      DECLARE paper_row manuscripts; version_key uuid;
      BEGIN
        IF acting_role() IS DISTINCT FROM 'admin' OR candidate=principal()
          OR NOT EXISTS(SELECT FROM user_roles WHERE account=principal() AND role='admin')
          THEN RETURN 0; END IF;
        SELECT * INTO paper_row FROM manuscripts WHERE id=target FOR UPDATE;
        IF NOT FOUND OR paper_row.state IN ('Draft','Withdrawn','Processing')
           OR paper_row.owner_id IN (candidate,principal()) THEN RETURN 0; END IF;
        IF paper_row.revision<>expected THEN RETURN -1; END IF;
        SELECT id INTO version_key FROM versions WHERE paper=target AND submitted_at IS NOT NULL
          ORDER BY number DESC LIMIT 1;
        IF version_key IS NULL OR NOT EXISTS(
           SELECT FROM users u JOIN user_roles r ON u.id=r.account WHERE u.id=candidate
           AND u.status='active' AND u.verified_at IS NOT NULL AND r.role='editor'
        ) OR EXISTS(
           SELECT FROM versions v CROSS JOIN LATERAL jsonb_array_elements(v.metadata->'authors') a
           JOIN users u ON lower(u.email)=lower(a->>'email')
           WHERE v.paper=target AND u.id IN (candidate,principal())
        ) THEN RETURN 0; END IF;
        UPDATE manuscripts SET editor_id=candidate,revision=revision+1,updated_at=now()
          WHERE id=target;
        INSERT INTO manuscript_events(version_id,kind,role)
          VALUES(version_key,'editor_assigned','admin');
        RETURN expected+1;
      END $$;
    REVOKE ALL ON FUNCTION routing_queue(),assign_editor(uuid,uuid,int) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION routing_queue(),assign_editor(uuid,uuid,int) TO peerlens_api;
    """)


def downgrade() -> None:
    op.execute("""
    DROP FUNCTION routing_queue(),assign_editor(uuid,uuid,int);
    DROP TABLE corrections,extractions,pdf_jobs,documents,manuscript_events,versions,manuscripts;
    DROP FUNCTION freeze_submission(),parsing_pdf();
    """)
