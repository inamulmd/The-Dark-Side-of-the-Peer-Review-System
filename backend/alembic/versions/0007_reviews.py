"""Private review drafts, scoped retrieval and attested submission."""

from alembic import op

revision = "0007_reviews"
down_revision = "0006_screening"


def upgrade() -> None:
    op.execute("""
    ALTER TABLE review_offers DROP CONSTRAINT review_offers_state_check;
    ALTER TABLE review_offers ADD CONSTRAINT review_offers_state_check CHECK
      (state IN ('pending','accepted','expired','declined','conflict','revoked','completed'));

    CREATE FUNCTION active_review(ticket uuid) RETURNS boolean
      LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      SELECT EXISTS(SELECT FROM review_offers o WHERE o.id=ticket AND o.reviewer=principal()
        AND acting_role()='reviewer' AND o.state='accepted' AND offer_valid(o.id,o.policy))
      $$;
    CREATE FUNCTION review_source(ticket uuid,current_policy text)
      RETURNS TABLE(paper uuid, version_id uuid, document_id uuid, sha256 text, sections jsonb)
      LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      SELECT v.paper,v.id,e.document_id,e.sha256,e.evidence->'sections'
      FROM review_offers o JOIN versions v ON v.id=o.version_id
        JOIN extractions e ON e.version_id=v.id AND e.document_id=v.submitted_document
      WHERE o.id=ticket AND o.policy=current_policy AND active_review(ticket)
      $$;
    REVOKE ALL ON FUNCTION active_review(uuid),review_source(uuid,text) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION active_review(uuid),review_source(uuid,text) TO peerlens_api;

    CREATE TABLE reviews (
       id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
       assignment_id uuid UNIQUE NOT NULL REFERENCES review_offers,
       revision int NOT NULL DEFAULT 1,
       summary text NOT NULL DEFAULT '',private_note text NOT NULL DEFAULT '',
       recommendation text CHECK(recommendation IN ('accept','minor_revision','major_revision','reject')),
       comments jsonb NOT NULL DEFAULT '[]',incorporated jsonb NOT NULL DEFAULT '[]',
       attested boolean NOT NULL DEFAULT false,submitted_at timestamptz,invalidated_at timestamptz,
       invalidation_reason text,
       CHECK((submitted_at IS NOT NULL)=attested),
       CHECK(NOT attested OR (length(trim(summary))>0 AND recommendation IS NOT NULL)),
       CHECK(invalidated_at IS NULL OR (attested AND length(trim(invalidation_reason))>=3))
    );
    CREATE TABLE review_scores (
       review_id uuid NOT NULL REFERENCES reviews,
       criterion text NOT NULL CHECK(criterion IN ('originality','methodology','technical_quality',
          'writing_clarity','significance','experimental_evaluation','reproducibility')),
       value smallint NOT NULL CHECK(value BETWEEN 1 AND 5),
       PRIMARY KEY(review_id,criterion)
    );
    ALTER TABLE reviews ENABLE ROW LEVEL SECURITY;
    ALTER TABLE reviews FORCE ROW LEVEL SECURITY;
    CREATE POLICY review_visible ON reviews FOR SELECT USING(
       active_review(assignment_id) OR (attested AND EXISTS(
        SELECT FROM review_offers o WHERE o.id=assignment_id AND
          ((acting_role()='reviewer' AND o.reviewer=principal()) OR acting_role()='editor'))));
    CREATE POLICY own_review_insert ON reviews FOR INSERT WITH CHECK(active_review(assignment_id) AND NOT attested);
    CREATE POLICY own_review_update ON reviews FOR UPDATE USING(
       active_review(assignment_id) OR (attested AND invalidated_at IS NULL AND acting_role()='reviewer'
         AND EXISTS(SELECT FROM review_offers o WHERE o.id=assignment_id AND o.reviewer=principal())))
       WITH CHECK(acting_role()='reviewer' AND EXISTS(SELECT FROM review_offers o
          WHERE o.id=assignment_id AND o.reviewer=principal()));
    GRANT SELECT,INSERT(assignment_id),UPDATE(summary,private_note,recommendation,comments,incorporated,
      attested,submitted_at,revision,invalidated_at,invalidation_reason) ON reviews TO peerlens_api;
    ALTER TABLE review_scores ENABLE ROW LEVEL SECURITY;
    ALTER TABLE review_scores FORCE ROW LEVEL SECURITY;
    CREATE POLICY visible_scores ON review_scores FOR SELECT USING(EXISTS(
        SELECT FROM reviews WHERE id=review_id));
    CREATE POLICY editable_scores ON review_scores USING(EXISTS(
        SELECT FROM reviews WHERE id=review_id AND NOT attested AND active_review(assignment_id)));
    GRANT SELECT,INSERT,DELETE ON review_scores TO peerlens_api;

    CREATE TABLE review_chunks (
       id uuid PRIMARY KEY DEFAULT gen_random_uuid(),assignment_id uuid NOT NULL REFERENCES review_offers,
       fingerprint text NOT NULL,ordinal int NOT NULL,part int NOT NULL,section text NOT NULL,
       page int NOT NULL, start_at int NOT NULL,end_at int NOT NULL,quote text NOT NULL,
       boxes jsonb NOT NULL, embedding vector(384) NOT NULL,clipped boolean NOT NULL,
       CHECK(page>0 AND start_at>=0 AND end_at-start_at=length(quote)),
       UNIQUE(assignment_id,fingerprint,ordinal)
    );
    CREATE TABLE review_jobs (
       id uuid PRIMARY KEY DEFAULT gen_random_uuid(),assignment_id uuid NOT NULL REFERENCES review_offers,
       requested_by uuid NOT NULL REFERENCES users,category text NOT NULL,
       fingerprint text NOT NULL, status text NOT NULL DEFAULT 'queued'
         CHECK(status IN ('queued','running','succeeded','failed','cancelled')),
       created_at timestamptz NOT NULL DEFAULT now(), started_at timestamptz,finished_at timestamptz,
       error_code text,trace jsonb NOT NULL DEFAULT '{}'
    );
    CREATE UNIQUE INDEX one_review_job ON review_jobs(assignment_id) WHERE status IN ('queued','running');
    CREATE TABLE review_suggestions (
       id uuid PRIMARY KEY DEFAULT gen_random_uuid(),assignment_id uuid NOT NULL REFERENCES review_offers,
       job_id uuid UNIQUE NOT NULL REFERENCES review_jobs,original jsonb NOT NULL,
       disposition text NOT NULL DEFAULT 'pending' CHECK(disposition IN ('pending','accept','edit','reject')),
       edited_text text,decided_at timestamptz,
       CHECK((disposition='edit')=(edited_text IS NOT NULL))
    );
    CREATE TABLE review_evidence (
       suggestion_id uuid PRIMARY KEY REFERENCES review_suggestions,
       assignment_id uuid NOT NULL REFERENCES review_offers, chunk_id uuid NOT NULL REFERENCES review_chunks,
       citation jsonb NOT NULL,checked_at timestamptz NOT NULL DEFAULT now()
    );
    GRANT SELECT,INSERT ON review_chunks,review_jobs,review_suggestions,review_evidence TO peerlens_api;
    GRANT UPDATE(disposition,edited_text,decided_at) ON review_suggestions TO peerlens_api;
    GRANT UPDATE(status,started_at,finished_at,error_code,trace) ON review_jobs TO peerlens_api;
    """)
    for table in ("review_chunks", "review_jobs", "review_suggestions", "review_evidence"):
        op.execute(f"""
           ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
           ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
           CREATE POLICY assigned_only ON {table} USING(active_review(assignment_id));
        """)
    op.execute("""
    CREATE POLICY lease_review ON review_jobs USING(parsing_pdf());

    CREATE FUNCTION seal_review() RETURNS trigger LANGUAGE plpgsql
       SECURITY DEFINER SET search_path=pg_catalog,public AS $$
    BEGIN
      IF OLD.attested THEN
        IF OLD.invalidated_at IS NOT NULL OR NEW.invalidated_at IS NULL OR
          (to_jsonb(OLD)-ARRAY['invalidation_reason','invalidated_at','revision']) IS DISTINCT FROM
          (to_jsonb(NEW)-ARRAY['invalidation_reason','invalidated_at','revision']) THEN
          RAISE EXCEPTION 'Submitted reviews are immutable';
        END IF;
      ELSIF NEW.attested THEN
        IF (SELECT count(*) FROM review_scores WHERE review_id=NEW.id)<>7
          OR NOT active_review(NEW.assignment_id) THEN RAISE EXCEPTION 'Review incomplete'; END IF;
      END IF;
      RETURN NEW;
    END $$;
    CREATE TRIGGER freeze_review BEFORE UPDATE ON reviews FOR EACH ROW EXECUTE FUNCTION seal_review();

    DROP TRIGGER check_offer ON review_offers;
    CREATE TRIGGER check_offer BEFORE INSERT OR UPDATE ON review_offers FOR EACH ROW
      WHEN (NEW.state<>'completed' AND NEW.state<>'conflict') EXECUTE FUNCTION guard_offer();
    CREATE FUNCTION verify_completion() RETURNS trigger LANGUAGE plpgsql
      SECURITY DEFINER SET search_path=pg_catalog,public AS $$
    BEGIN
      IF TG_OP='INSERT' OR OLD.reviewer IS DISTINCT FROM principal() OR acting_role()<>'reviewer'
        OR (NEW.state='completed' AND (OLD.state<>'accepted' OR NOT EXISTS(
          SELECT FROM reviews WHERE assignment_id=OLD.id AND attested AND invalidated_at IS NULL)))
        OR (NEW.state='conflict' AND OLD.state NOT IN ('pending','accepted') AND
          (OLD.state<>'completed' OR NOT EXISTS(SELECT FROM reviews
            WHERE assignment_id=OLD.id AND invalidated_at IS NOT NULL)))
        THEN RAISE EXCEPTION 'Invalid close'; END IF;
      IF OLD.state='completed' AND NEW.state='conflict' THEN
        UPDATE review_activity SET completed_at=NULL,state='invalid' WHERE id=OLD.id;
      END IF;
      NEW.updated_at:=clock_timestamp();
      RETURN NEW;
    END $$;
    CREATE TRIGGER completion_guard BEFORE INSERT OR UPDATE ON review_offers FOR EACH ROW
      WHEN (NEW.state IN ('completed','conflict')) EXECUTE FUNCTION verify_completion();

    CREATE FUNCTION review_closed() RETURNS trigger LANGUAGE plpgsql
      SECURITY DEFINER SET search_path=pg_catalog,public AS $$
    BEGIN
      UPDATE review_jobs SET status='cancelled',finished_at=now(),error_code='closed'
        WHERE assignment_id=NEW.id AND status IN ('queued','running');
      IF NEW.state='completed' THEN
        UPDATE review_activity SET state='completed',completed_at=NEW.updated_at WHERE id=NEW.id;
      END IF;
      RETURN NEW;
    END $$;
    CREATE TRIGGER zz_review_closed AFTER UPDATE ON review_offers FOR EACH ROW
      WHEN (NEW.state IN ('completed','revoked','conflict')) EXECUTE FUNCTION review_closed();

    CREATE FUNCTION finish_review() RETURNS trigger LANGUAGE plpgsql
      SECURITY DEFINER SET search_path=pg_catalog,public AS $$
    BEGIN
      UPDATE review_offers SET state=CASE WHEN NEW.invalidated_at IS NULL THEN 'completed' ELSE 'conflict' END,
        reason=NEW.invalidation_reason WHERE id=NEW.assignment_id;
      RETURN NEW;
    END $$;
    CREATE TRIGGER review_finished AFTER UPDATE ON reviews FOR EACH ROW
      WHEN (NEW.attested AND (NOT OLD.attested OR NEW.invalidated_at IS DISTINCT FROM OLD.invalidated_at))
      EXECUTE FUNCTION finish_review();
    """)


def downgrade() -> None:
    op.execute("""
    DROP TRIGGER zz_review_closed ON review_offers;
    DROP TRIGGER completion_guard ON review_offers;
    DROP TRIGGER check_offer ON review_offers;
    DROP TRIGGER sync_offer ON review_offers;
    UPDATE review_offers SET state='revoked' WHERE state='completed';
    CREATE TRIGGER sync_offer AFTER INSERT OR UPDATE ON review_offers
      FOR EACH ROW EXECUTE FUNCTION synchronize_offer();
    CREATE TRIGGER check_offer BEFORE INSERT OR UPDATE ON review_offers
      FOR EACH ROW EXECUTE FUNCTION guard_offer();
    ALTER TABLE review_offers DROP CONSTRAINT review_offers_state_check;
    ALTER TABLE review_offers ADD CONSTRAINT review_offers_state_check CHECK
      (state IN ('pending','accepted','expired','declined','conflict','revoked'));
    DROP TABLE review_evidence,review_suggestions,review_jobs,review_chunks,review_scores,reviews;
    DROP FUNCTION review_source(uuid,text),active_review(uuid),seal_review(),finish_review(),
      review_closed(),verify_completion();
    """)
