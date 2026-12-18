"""Revision rounds, human analysis decisions and local review workflows."""

from alembic import op

revision = "0008_analysis"
down_revision = "0007_reviews"


def upgrade() -> None:
    op.execute("""
    ALTER TABLE review_jobs ADD COLUMN workflow text NOT NULL DEFAULT 'single'
      CHECK(workflow IN ('single','team'));
    ALTER TABLE manuscripts DROP CONSTRAINT manuscripts_state_check;
    ALTER TABLE manuscripts ADD CONSTRAINT manuscripts_state_check CHECK(state IN
      ('Draft','Submitted','Screening','Processing','Failed','Extracted','Withdrawn','RevisionRequested'));

    CREATE TABLE revision_requests(
      version_id uuid PRIMARY KEY REFERENCES versions, editor uuid NOT NULL REFERENCES users,
      note text NOT NULL,created_at timestamptz NOT NULL DEFAULT now());
    CREATE TABLE revision_responses(
      version_id uuid PRIMARY KEY REFERENCES versions, letter text NOT NULL);
    CREATE TABLE analysis_decisions(
      id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
      version_id uuid NOT NULL REFERENCES versions,editor uuid NOT NULL REFERENCES users,
      kind text NOT NULL CHECK(kind IN ('reporting','concern','disagreement')),
      item text NOT NULL, status text NOT NULL,reason text NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now());
    CREATE INDEX decisions_version ON analysis_decisions(version_id,kind,item,id DESC);
    ALTER TABLE revision_requests ENABLE ROW LEVEL SECURITY;
    ALTER TABLE revision_responses ENABLE ROW LEVEL SECURITY;
    ALTER TABLE analysis_decisions ENABLE ROW LEVEL SECURITY;
    ALTER TABLE revision_requests FORCE ROW LEVEL SECURITY;
    ALTER TABLE revision_responses FORCE ROW LEVEL SECURITY;
    ALTER TABLE analysis_decisions FORCE ROW LEVEL SECURITY;
    CREATE POLICY visible_request ON revision_requests FOR SELECT USING(
      EXISTS(SELECT FROM versions WHERE id=version_id));
    CREATE POLICY issue_request ON revision_requests FOR INSERT WITH CHECK(
      acting_role()='editor' AND editor=principal() AND EXISTS(SELECT FROM versions WHERE id=version_id));
    CREATE POLICY visible_response ON revision_responses FOR SELECT USING(
      EXISTS(SELECT FROM versions WHERE id=version_id));
    CREATE POLICY draft_response ON revision_responses FOR ALL USING(
      acting_role()='author' AND EXISTS(SELECT FROM versions WHERE id=version_id AND submitted_at IS NULL));
    CREATE POLICY handling_editor ON analysis_decisions USING(
      acting_role()='editor' AND EXISTS(SELECT FROM versions WHERE id=version_id))
      WITH CHECK(acting_role()='editor' AND editor=principal() AND EXISTS(SELECT FROM versions WHERE id=version_id));
    GRANT SELECT,INSERT ON revision_requests,revision_responses,analysis_decisions TO peerlens_api;
    GRANT UPDATE(letter) ON revision_responses TO peerlens_api;

    ALTER FUNCTION routing_queue() RENAME TO routing_history;
    REVOKE EXECUTE ON FUNCTION routing_history() FROM peerlens_api;
    CREATE FUNCTION routing_queue() RETURNS TABLE(
      id uuid,received timestamptz,editor_id uuid,state text,revision int)
      LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      SELECT DISTINCT ON (r.id) r.* FROM routing_history() r ORDER BY r.id,r.received DESC $$;
    REVOKE ALL ON FUNCTION routing_queue() FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION routing_queue() TO peerlens_api;
    """)


def downgrade() -> None:
    op.execute("""
    DROP FUNCTION routing_queue();
    ALTER FUNCTION routing_history() RENAME TO routing_queue;
    GRANT EXECUTE ON FUNCTION routing_queue() TO peerlens_api;
    DROP TABLE analysis_decisions,revision_requests,revision_responses;
    UPDATE manuscripts SET state='Extracted' WHERE state='RevisionRequested';
    ALTER TABLE manuscripts DROP CONSTRAINT manuscripts_state_check;
    ALTER TABLE manuscripts ADD CONSTRAINT manuscripts_state_check CHECK(state IN
      ('Draft','Submitted','Screening','Processing','Failed','Extracted','Withdrawn'));
    ALTER TABLE review_jobs DROP COLUMN workflow;
    """)
