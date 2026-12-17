"""Immutable ranking evidence and a bounded projection for the handling editor."""

from alembic import op

revision = "0005_ranking"
down_revision = "0004_semantic_index"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE publication_checks (
      publication_id uuid PRIMARY KEY REFERENCES publications ON DELETE CASCADE,
      checked_by uuid NOT NULL REFERENCES users,
      evidence text NOT NULL CHECK(length(trim(evidence)) BETWEEN 3 AND 500),
      checked_at timestamptz NOT NULL DEFAULT now()
    );
    ALTER TABLE publication_checks ENABLE ROW LEVEL SECURITY;
    ALTER TABLE publication_checks FORCE ROW LEVEL SECURITY;
    CREATE POLICY visible_check ON publication_checks FOR SELECT USING (
      EXISTS(SELECT FROM publications WHERE id=publication_id));
    CREATE POLICY independent_check ON publication_checks FOR INSERT WITH CHECK (
      acting_role()='editor' AND checked_by=principal()
      AND EXISTS(SELECT FROM publications WHERE id=publication_id AND account<>principal()));
    GRANT SELECT,INSERT ON publication_checks TO peerlens_api;

    -- Import-only until invitation and assignment workflows exist.
    CREATE TABLE review_activity (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      reviewer uuid NOT NULL REFERENCES reviewer_profiles,
      version_id uuid REFERENCES versions,
      state text NOT NULL CHECK(state IN ('reserved','assigned','completed','cancelled','invalid')),
      deadline timestamptz NOT NULL, completed_at timestamptz,
      CHECK((state='completed')=(completed_at IS NOT NULL))
    );
    CREATE INDEX reviewer_load ON review_activity(reviewer);
    CREATE TABLE ranking_flags (
      version_id uuid REFERENCES versions, reviewer uuid REFERENCES reviewer_profiles,
      reason text CHECK(reason IN ('confirmed_conflict','declared_conflict','unresolved_identity','incomplete_coverage')),
      PRIMARY KEY(version_id,reviewer,reason)
    );
    CREATE TABLE equivalent_works (
      version_id uuid REFERENCES versions,
      publication_id uuid REFERENCES publications ON DELETE CASCADE,
      PRIMARY KEY(version_id,publication_id)
    );
    CREATE FUNCTION own_occupied_slots() RETURNS int
      LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      SELECT count(*)::int FROM review_activity WHERE reviewer=principal()
        AND (state='assigned' OR (state='reserved' AND deadline>now()))
      $$;
    REVOKE ALL ON FUNCTION own_occupied_slots() FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION own_occupied_slots() TO peerlens_api;

    CREATE FUNCTION ranking_pool(target uuid) RETURNS SETOF jsonb
      LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      WITH paper AS (
        SELECT v.id,m.owner_id,v.metadata->'authors' AS authors,v.paper
        FROM versions v JOIN manuscripts m ON m.id=v.paper
        JOIN users editor ON editor.id=m.editor_id
        JOIN user_roles er ON er.account=editor.id AND er.role='editor'
        WHERE v.id=target AND m.editor_id=principal() AND acting_role()='editor'
          AND m.state='Extracted' AND editor.status='active' AND v.submitted_at IS NOT NULL
      ), authors AS (SELECT jsonb_array_elements(authors) AS info FROM paper)
      SELECT jsonb_build_object(
        'id',u.id,'name',u.display_name,'available',p.available,'capacity',p.capacity,
        'interests',p.interests,'revision',p.revision,
        'domains',ARRAY(SELECT label FROM reviewer_tags WHERE account=u.id AND kind='domain' ORDER BY label),
        'tags',ARRAY(SELECT label FROM reviewer_tags WHERE account=u.id AND kind<>'domain' ORDER BY label),
        'works',ARRAY(SELECT jsonb_build_object('id',w.id,'title',w.title,'abstract',w.abstract,
            'doi',w.doi,'published',w.published,'verified',c.publication_id IS NOT NULL,
            'target_equivalent',eq.publication_id IS NOT NULL)
            FROM publications w LEFT JOIN publication_checks c ON c.publication_id=w.id
            LEFT JOIN equivalent_works eq ON eq.version_id=target AND eq.publication_id=w.id
            WHERE w.account=u.id ORDER BY w.id),
        'assigned',activity.assigned,'reserved',activity.reserved,'overdue',activity.overdue,
        'completed',activity.completed,'on_time',activity.on_time,
        'blocks',array_remove(ARRAY[
          CASE WHEN u.id=paper.owner_id OR EXISTS(SELECT FROM authors WHERE lower(trim(info->>'email'))=u.email)
            THEN 'author' END,
          CASE WHEN u.id=principal() THEN 'handling_editor' END,
          CASE WHEN activity.duplicate THEN 'duplicate_assignment' END
        ],NULL) || ARRAY(SELECT reason FROM ranking_flags WHERE version_id=target AND reviewer=u.id
          AND reason IN ('confirmed_conflict','declared_conflict') ORDER BY reason),
        'holds',array_remove(ARRAY[
          CASE WHEN NOT EXISTS(SELECT FROM authors WHERE lower(trim(info->>'email'))=u.email)
            AND EXISTS(SELECT FROM authors WHERE lower(trim(info->>'name'))=lower(trim(u.display_name)))
            THEN 'name_overlap' END,
          CASE WHEN affiliation.total=0 THEN 'missing_affiliation'
               WHEN affiliation.overlap THEN 'shared_institution' END
        ],NULL) || ARRAY(SELECT reason FROM ranking_flags WHERE version_id=target AND reviewer=u.id
          AND reason IN ('unresolved_identity','incomplete_coverage') ORDER BY reason)
      )
      FROM paper CROSS JOIN reviewer_profiles p JOIN users u ON u.id=p.account
      JOIN user_roles r ON r.account=u.id AND r.role='reviewer'
      CROSS JOIN LATERAL (
        SELECT count(*) AS total,bool_or(lower(trim(i.name)) IN
          (SELECT lower(trim(info->>'affiliation')) FROM authors)) AS overlap
        FROM affiliations a JOIN institutions i ON a.institution=i.id
        WHERE a.account=u.id AND a.starts<=current_date AND (a.ends IS NULL OR a.ends>=current_date)
      ) affiliation
      CROSS JOIN LATERAL (
        SELECT count(*) FILTER(WHERE state='assigned') AS assigned,
          count(*) FILTER(WHERE state='reserved' AND deadline>now()) AS reserved,
          count(*) FILTER(WHERE state='assigned' AND deadline<now()) AS overdue,
          count(*) FILTER(WHERE state='completed' AND completed_at<now()) AS completed,
          count(*) FILTER(WHERE state='completed' AND completed_at<now() AND completed_at<=deadline) AS on_time,
          bool_or(version_id IN (SELECT id FROM versions WHERE versions.paper=paper.paper)
            AND (state IN ('assigned','completed') OR (state='reserved' AND deadline>now()))) AS duplicate
        FROM review_activity WHERE reviewer=u.id
      ) activity
      WHERE p.available AND u.status='active' ORDER BY u.id
      $$;
    REVOKE ALL ON FUNCTION ranking_pool(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION ranking_pool(uuid) TO peerlens_api;

    CREATE TABLE ranking_runs (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      requested_by uuid NOT NULL REFERENCES users,
      version_id uuid NOT NULL REFERENCES versions,
      index_id uuid NOT NULL REFERENCES semantic_jobs,
      policy text NOT NULL, source_hash text NOT NULL,
      k int NOT NULL CHECK(k BETWEEN 1 AND 50), weights jsonb NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now(),finished_at timestamptz,
      status text NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','running','failed','succeeded')),
      attempts int NOT NULL DEFAULT 0,lease_until timestamptz,error_code text
    );
    CREATE INDEX latest_run ON ranking_runs(version_id,created_at DESC);
    CREATE INDEX ready_run ON ranking_runs(created_at) WHERE status IN ('queued','running');
    CREATE TABLE ranking_candidates (
      run_id uuid REFERENCES ranking_runs, reviewer uuid REFERENCES reviewer_profiles,
      detail jsonb NOT NULL, PRIMARY KEY(run_id,reviewer)
    );
    CREATE TABLE ranking_features (
      run_id uuid,reviewer uuid,features jsonb NOT NULL,
      PRIMARY KEY(run_id,reviewer),
      FOREIGN KEY(run_id,reviewer) REFERENCES ranking_candidates
    );
    ALTER TABLE ranking_runs ENABLE ROW LEVEL SECURITY;
    ALTER TABLE ranking_runs FORCE ROW LEVEL SECURITY;
    CREATE POLICY visible_run ON ranking_runs USING (
      parsing_pdf() OR (acting_role()='editor' AND requested_by=principal()
        AND EXISTS(SELECT FROM semantic_jobs j WHERE j.id=index_id
          AND j.version_id=ranking_runs.version_id AND j.status='succeeded')));
    GRANT SELECT,INSERT,UPDATE(status,attempts,lease_until,finished_at,error_code)
        ON ranking_runs TO peerlens_api;
    """)
    for table in ("ranking_candidates", "ranking_features"):
        op.execute(f"""
        ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
        ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
        CREATE POLICY visible_evidence ON {table} FOR SELECT USING (
          EXISTS(SELECT FROM ranking_runs WHERE id=run_id AND status='succeeded'));
        CREATE POLICY write_evidence ON {table} FOR INSERT WITH CHECK (
          EXISTS(SELECT FROM ranking_runs WHERE id=run_id AND status='running'));
        GRANT SELECT,INSERT ON {table} TO peerlens_api;
        """)


def downgrade() -> None:
    op.execute("""
    DROP TABLE ranking_features,ranking_candidates,ranking_runs;
    DROP FUNCTION ranking_pool(uuid),own_occupied_slots();
    DROP TABLE ranking_flags,equivalent_works,review_activity,publication_checks;
    """)
