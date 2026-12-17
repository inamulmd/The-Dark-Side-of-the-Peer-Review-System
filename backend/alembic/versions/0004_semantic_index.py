"""Private 384-dimensional representations and opt-in reviewer expertise."""

from alembic import op

revision = "0004_semantic_index"
down_revision = "0003_manuscripts"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE reviewer_profiles (
        account uuid PRIMARY KEY REFERENCES users,
        interests text NOT NULL DEFAULT '',
        available boolean NOT NULL DEFAULT false,
        capacity smallint NOT NULL DEFAULT 1 CHECK(capacity BETWEEN 0 AND 100),
        revision integer NOT NULL DEFAULT 1,
        CHECK(NOT available OR capacity>0)
    );
    CREATE TABLE reviewer_tags (
        account uuid NOT NULL REFERENCES reviewer_profiles,
        kind text NOT NULL CHECK(kind IN ('keyword','expertise','domain')),
        label text NOT NULL CHECK(length(trim(label))>0),
        domain_id uuid REFERENCES domains,
        CHECK((kind='domain')=(domain_id IS NOT NULL)),
        PRIMARY KEY(account,kind,label)
    );
    CREATE TABLE publications (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        account uuid NOT NULL REFERENCES reviewer_profiles,
        title text NOT NULL, abstract text NOT NULL,
        doi text, published date, source text NOT NULL,
        title_key text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE(account,doi), UNIQUE(account,title_key)
    );
    CREATE TABLE encoder_models (
        fingerprint text PRIMARY KEY, contract jsonb NOT NULL,
        CHECK(contract->>'license'='Apache-2.0' AND (contract->>'dimension')::int=384)
    );
    CREATE TABLE semantic_jobs (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        requested_by uuid NOT NULL REFERENCES users,
        version_id uuid REFERENCES extractions(version_id),
        reviewer uuid REFERENCES reviewer_profiles,
        fingerprint text NOT NULL REFERENCES encoder_models,
        pipeline text NOT NULL, source_hash text NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),finished_at timestamptz,
        status text NOT NULL DEFAULT 'queued' CHECK(status IN
          ('queued','running','failed','succeeded','obsolete')),
        attempts int NOT NULL DEFAULT 0, lease_until timestamptz, error_code text,
        report jsonb,
        CHECK(num_nonnulls(version_id,reviewer)=1)
    );
    CREATE UNIQUE INDEX current_paper_index ON semantic_jobs(version_id)
      WHERE status IN ('queued','running','succeeded');
    CREATE UNIQUE INDEX current_profile_index ON semantic_jobs(reviewer)
      WHERE status IN ('queued','running','succeeded');
    CREATE INDEX ready_semantic ON semantic_jobs(created_at) WHERE status IN ('queued','running');
    CREATE TABLE representations (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        job_id uuid NOT NULL REFERENCES semantic_jobs,
        kind text NOT NULL CHECK(kind IN ('manuscript','chunk','profile','publication')),
        ordinal int NOT NULL,
        publication_id uuid REFERENCES publications ON DELETE CASCADE,
        embedding vector(384) NOT NULL,
        page int,section text,part int,start_at int,end_at int,quote text,
        UNIQUE(job_id,kind,ordinal),
        CHECK((kind='publication')=(publication_id IS NOT NULL)),
        CHECK(kind<>'chunk' OR (page>0 AND part>=0 AND start_at>=0 AND
          end_at>start_at AND length(quote)=end_at-start_at))
    );
    CREATE FUNCTION reviewer_name(target uuid) RETURNS text
      LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      SELECT u.display_name FROM users u JOIN user_roles r ON r.account=u.id
      WHERE u.id=target AND u.status='active' AND r.role='reviewer'
        AND acting_role()='editor' AND EXISTS(
          SELECT FROM user_roles WHERE account=principal() AND role='editor')
      $$;
    REVOKE ALL ON FUNCTION reviewer_name(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION reviewer_name(uuid) TO peerlens_api;
    ALTER TABLE reviewer_profiles ENABLE ROW LEVEL SECURITY;
    ALTER TABLE reviewer_profiles FORCE ROW LEVEL SECURITY;
    CREATE POLICY reviewer_self ON reviewer_profiles USING (
        account=principal() AND acting_role()='reviewer'
    );
    CREATE POLICY published_profile ON reviewer_profiles FOR SELECT USING (
        available AND acting_role()='editor' AND reviewer_name(account) IS NOT NULL
    );
    GRANT SELECT,INSERT,UPDATE ON reviewer_profiles TO peerlens_api;
    GRANT SELECT,INSERT,DELETE ON reviewer_tags,publications TO peerlens_api;
    GRANT SELECT,INSERT ON encoder_models TO peerlens_api;
    ALTER TABLE semantic_jobs ENABLE ROW LEVEL SECURITY;
    ALTER TABLE semantic_jobs FORCE ROW LEVEL SECURITY;
    CREATE POLICY scoped_index ON semantic_jobs USING (
        parsing_pdf() OR
        (acting_role()='reviewer' AND reviewer=principal()) OR
        (acting_role()='editor' AND requested_by=principal() AND EXISTS(
          SELECT FROM versions v WHERE v.id=semantic_jobs.version_id))
    );
    GRANT SELECT,INSERT,UPDATE ON semantic_jobs TO peerlens_api;
    ALTER TABLE representations ENABLE ROW LEVEL SECURITY;
    ALTER TABLE representations FORCE ROW LEVEL SECURITY;
    CREATE POLICY scoped_vectors ON representations USING (
        EXISTS(SELECT FROM semantic_jobs j WHERE j.id=job_id AND j.status IN ('running','succeeded'))
    );
    GRANT SELECT,INSERT ON representations TO peerlens_api;
    CREATE FUNCTION expire_semantics() RETURNS trigger LANGUAGE plpgsql
      SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      BEGIN
        UPDATE semantic_jobs SET status='obsolete',lease_until=NULL
          WHERE version_id IN (SELECT id FROM versions WHERE paper=NEW.id)
          AND status<>'obsolete';
        RETURN NEW;
      END $$;
    CREATE TRIGGER expire_assignment AFTER UPDATE ON manuscripts FOR EACH ROW
      WHEN (OLD.editor_id IS DISTINCT FROM NEW.editor_id OR NEW.state='Withdrawn')
      EXECUTE FUNCTION expire_semantics();
    """)
    for table in ("reviewer_tags", "publications"):
        op.execute(f"""
          ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
          ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
          CREATE POLICY owned_fields ON {table} USING (
              account=principal() AND acting_role()='reviewer'
          );
          CREATE POLICY shared_fields ON {table} FOR SELECT USING (
              acting_role()='editor' AND EXISTS(
                SELECT FROM reviewer_profiles p WHERE p.account={table}.account)
          );
        """)


def downgrade() -> None:
    op.execute("""
    DROP TRIGGER expire_assignment ON manuscripts;
    DROP FUNCTION expire_semantics();
    DROP TABLE representations,semantic_jobs,encoder_models,publications,reviewer_tags,reviewer_profiles;
    DROP FUNCTION reviewer_name(uuid);
    """)
