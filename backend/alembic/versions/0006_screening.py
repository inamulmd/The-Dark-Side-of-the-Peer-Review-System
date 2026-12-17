"""Case-scoped evidence, human decisions, review reservations and permitted sources."""

from alembic import op

revision = "0006_screening"
down_revision = "0005_ranking"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE professional_links (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      version_id uuid NOT NULL REFERENCES versions, reviewer uuid NOT NULL REFERENCES reviewer_profiles,
      author_index int NOT NULL CHECK(author_index>=0),
      kind text NOT NULL CHECK(kind IN ('coauthor','supervisor','supervisee','project','collaboration',
                                        'reviewer_work','author_work','declaration')),
      label text NOT NULL, via text, occurred date, ended date, verified boolean NOT NULL,
      source text NOT NULL, recorded_by uuid NOT NULL REFERENCES users,
      observed_at timestamptz NOT NULL DEFAULT now(),
      CHECK (ended IS NULL OR occurred<=ended)
    );
    CREATE INDEX case_links ON professional_links(version_id,reviewer);
    CREATE TABLE conflict_decisions (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(), version_id uuid NOT NULL REFERENCES versions,
      reviewer uuid NOT NULL REFERENCES reviewer_profiles, finding text NOT NULL,
      result text NOT NULL CHECK(result IN ('clear','confirm')), rationale text NOT NULL,
      editor uuid NOT NULL REFERENCES users, created_at timestamptz NOT NULL DEFAULT now(),
      evidence jsonb NOT NULL, UNIQUE(version_id,reviewer,finding)
    );
    CREATE TABLE comparison_sources (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(), version_id uuid NOT NULL REFERENCES versions,
      editor uuid NOT NULL REFERENCES users, title text NOT NULL, source text NOT NULL,
      section text NOT NULL, page int NOT NULL CHECK(page>0), passage text NOT NULL,
      rights text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), revoked_at timestamptz
    );
    CREATE INDEX corpus_scope ON comparison_sources(version_id,editor);
    CREATE TABLE similarity_reports (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(), version_id uuid NOT NULL REFERENCES versions,
      editor uuid NOT NULL REFERENCES users, created_at timestamptz NOT NULL DEFAULT now(),
      fingerprint text NOT NULL, result jsonb NOT NULL
    );
    """)
    for table in (
        "professional_links",
        "conflict_decisions",
        "comparison_sources",
        "similarity_reports",
    ):
        scope = (
            ""
            if table in ("professional_links", "conflict_decisions")
            else " AND editor=principal()"
        )
        op.execute(f"""
        ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
        ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
        CREATE POLICY assigned_only ON {table} USING (acting_role()='editor' {scope} AND
          EXISTS(SELECT FROM versions v WHERE v.id={table}.version_id));
        GRANT SELECT,INSERT ON {table} TO peerlens_api;
        """)
    op.execute("""
    GRANT UPDATE(revoked_at) ON comparison_sources TO peerlens_api;
    ALTER TABLE notifications DROP CONSTRAINT notifications_kind_check;
    ALTER TABLE notifications ADD CONSTRAINT notifications_kind_check
      CHECK(kind IN ('access_granted','password_changed','review_invited','review_changed'));

    CREATE TABLE review_offers (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(), version_id uuid NOT NULL REFERENCES versions,
      editor uuid NOT NULL REFERENCES users, reviewer uuid NOT NULL REFERENCES reviewer_profiles,
      run_id uuid NOT NULL REFERENCES ranking_runs, reviewer_name text NOT NULL,
      title text NOT NULL, abstract text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
      expires timestamptz NOT NULL, deadline timestamptz NOT NULL, CHECK(expires<deadline),
      state text NOT NULL DEFAULT 'pending' CHECK(state IN
        ('pending','accepted','expired','declined','conflict','revoked')),
      reason text, updated_at timestamptz NOT NULL DEFAULT now(), accepted_at timestamptz,
      policy text NOT NULL, eligibility text NOT NULL,
      CHECK (editor<>reviewer),
      FOREIGN KEY(run_id,reviewer) REFERENCES ranking_candidates
    );
    CREATE UNIQUE INDEX one_review ON review_offers(version_id,reviewer)
      WHERE state IN ('pending','accepted');
    CREATE INDEX offer_inbox ON review_offers(reviewer,created_at);
    ALTER TABLE review_offers ENABLE ROW LEVEL SECURITY;
    ALTER TABLE review_offers FORCE ROW LEVEL SECURITY;
    CREATE POLICY own_invitation ON review_offers USING(
      (acting_role()='reviewer' AND reviewer=principal()) OR
      (acting_role()='editor' AND EXISTS(SELECT FROM versions v WHERE v.id=review_offers.version_id)));
    GRANT SELECT,INSERT,UPDATE(state,reason) ON review_offers TO peerlens_api;

    -- The same profile lock serializes invitations and changes to capacity across papers.
    CREATE FUNCTION lock_review_capacity(target uuid,person uuid) RETURNS boolean
      LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      BEGIN
        IF acting_role() IS DISTINCT FROM 'editor' OR NOT EXISTS(
          SELECT FROM versions v JOIN manuscripts m ON m.id=v.paper WHERE v.id=target
          AND m.state='Extracted' AND m.editor_id=principal() AND m.mode='single_blind'
        ) THEN RETURN false; END IF;
        PERFORM 1 FROM users WHERE id=person FOR SHARE;
        PERFORM 1 FROM reviewer_profiles WHERE account=person AND available FOR UPDATE;
        RETURN FOUND;
      END $$;

    -- Only the hash is used when rechecking an offer. Identity rows stay private.
    CREATE FUNCTION eligibility_mark(target uuid, person uuid) RETURNS text
      LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      SELECT encode(sha256(convert_to(jsonb_build_array(
        target,person,m.editor_id,u.display_name,u.email,
        (SELECT jsonb_agg(jsonb_build_array(i.name,a.starts,a.ends) ORDER BY i.id,a.starts)
          FROM affiliations a JOIN institutions i ON i.id=a.institution WHERE a.account=person
          AND a.starts<=current_date AND (a.ends IS NULL OR a.ends>=current_date)),
        (SELECT jsonb_agg(l.id ORDER BY l.id) FROM professional_links l
          WHERE l.version_id=target AND l.reviewer=person
            AND l.kind NOT IN ('reviewer_work','author_work')),
        (SELECT jsonb_agg(d.id ORDER BY d.id) FROM conflict_decisions d
          WHERE d.version_id=target AND d.reviewer=person),
        (SELECT jsonb_agg(f.reason ORDER BY f.reason) FROM ranking_flags f
          WHERE f.version_id=target AND f.reviewer=person)
      )::text,'UTF8')),'hex')
      FROM versions v JOIN manuscripts m ON m.id=v.paper JOIN users u ON u.id=person
      JOIN users e ON e.id=m.editor_id
      WHERE v.id=target AND m.state='Extracted' AND m.mode='single_blind'
        AND u.status='active' AND e.status='active'
        AND EXISTS(SELECT FROM user_roles WHERE account=person AND role='reviewer')
        AND EXISTS(SELECT FROM user_roles WHERE account=e.id AND role='editor')
      $$;
    REVOKE ALL ON FUNCTION eligibility_mark(uuid,uuid) FROM PUBLIC;

    CREATE FUNCTION offer_valid(offer_id uuid, current_policy text) RETURNS boolean
      LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      SELECT o.policy=current_policy AND o.eligibility=eligibility_mark(o.version_id,o.reviewer)
        AND (o.state='accepted' OR
          (o.state='pending' AND o.expires>clock_timestamp() AND p.available))
        AND (SELECT count(*) FROM review_activity WHERE reviewer=o.reviewer AND
            (state='assigned' OR (state='reserved' AND deadline>clock_timestamp())))<=p.capacity
      FROM review_offers o JOIN reviewer_profiles p ON p.account=o.reviewer
      WHERE o.id=offer_id AND (parsing_pdf() OR
        (acting_role()='reviewer' AND o.reviewer=principal()) OR
        (acting_role()='editor' AND o.editor=principal()))
      $$;

    CREATE FUNCTION reviewer_pdf(target uuid,current_policy text) RETURNS TABLE(id uuid,content bytea)
      LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      SELECT d.id,d.content FROM review_offers o JOIN versions v ON v.id=o.version_id
      JOIN documents d ON d.id=v.submitted_document AND d.version_id=v.id
      WHERE o.version_id=target AND o.state='accepted' AND o.reviewer=principal()
        AND acting_role()='reviewer' AND offer_valid(o.id,current_policy)
      $$;

    CREATE FUNCTION guard_offer() RETURNS trigger LANGUAGE plpgsql
      SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      BEGIN
        IF TG_OP='INSERT' THEN
          IF NEW.editor<>principal() OR NOT lock_review_capacity(NEW.version_id,NEW.reviewer)
            OR NEW.state<>'pending' OR NEW.expires<=clock_timestamp()
            OR NOT EXISTS(SELECT FROM ranking_pool(NEW.version_id) AS p(item)
              WHERE item->>'id'=NEW.reviewer::text
              AND jsonb_array_length(item->'blocks')=0 AND
              (item->>'assigned')::int+(item->>'reserved')::int<(item->>'capacity')::int)
          THEN RAISE EXCEPTION 'Invalid offer'; END IF;
          NEW.eligibility:=eligibility_mark(NEW.version_id,NEW.reviewer);
        ELSE
          IF OLD.state NOT IN ('pending','accepted') OR NEW.state='pending' OR
            (OLD.state='accepted' AND NEW.state NOT IN ('revoked','conflict')) THEN
            RAISE EXCEPTION 'Closed offer'; END IF;
          IF NEW.state='accepted' THEN
            IF OLD.reviewer IS DISTINCT FROM principal() OR acting_role()<>'reviewer'
              OR offer_valid(OLD.id,OLD.policy) IS NOT TRUE THEN
              RAISE EXCEPTION 'Invalid acceptance'; END IF;
            NEW.accepted_at:=clock_timestamp();
          END IF;
          NEW.updated_at:=clock_timestamp();
        END IF;
        RETURN NEW;
      END $$;
    CREATE TRIGGER check_offer BEFORE INSERT OR UPDATE ON review_offers
      FOR EACH ROW EXECUTE FUNCTION guard_offer();

    CREATE FUNCTION synchronize_offer() RETURNS trigger LANGUAGE plpgsql
      SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      BEGIN
        IF TG_OP='INSERT' THEN
          INSERT INTO review_activity(id,version_id,reviewer,state,deadline)
            VALUES(NEW.id,NEW.version_id,NEW.reviewer,'reserved',NEW.expires);
          INSERT INTO notifications(account,role,kind) VALUES(NEW.reviewer,'reviewer','review_invited');
        ELSE
          UPDATE review_activity SET state=CASE WHEN NEW.state='accepted' THEN 'assigned' ELSE 'cancelled' END,
            deadline=NEW.deadline WHERE id=NEW.id;
          IF NEW.state='conflict' THEN
            INSERT INTO ranking_flags VALUES(NEW.version_id,NEW.reviewer,'declared_conflict') ON CONFLICT DO NOTHING;
          END IF;
          INSERT INTO notifications(account,role,kind) VALUES(NEW.editor,'editor','review_changed');
          IF NEW.state IN ('revoked','expired') THEN
            INSERT INTO notifications(account,role,kind) VALUES(NEW.reviewer,'reviewer','review_changed');
          END IF;
        END IF;
        INSERT INTO audit(actor,action,subject,detail)
          VALUES(principal(),'review_'||NEW.state,NEW.reviewer,NEW.id::text);
        RETURN NULL;
      END $$;
    CREATE TRIGGER sync_offer AFTER INSERT OR UPDATE ON review_offers
      FOR EACH ROW EXECUTE FUNCTION synchronize_offer();

    CREATE FUNCTION retire_offers(current_policy text) RETURNS void LANGUAGE plpgsql
      SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      BEGIN
        IF parsing_pdf() IS NOT TRUE THEN RETURN; END IF;
        UPDATE review_offers SET
          state=CASE WHEN state='pending' AND expires<=clock_timestamp() THEN 'expired' ELSE 'revoked' END,
          reason='Eligibility or invitation window changed'
          WHERE state IN ('pending','accepted') AND offer_valid(id,current_policy) IS NOT TRUE;
      END $$;

    CREATE FUNCTION close_case_offers() RETURNS trigger LANGUAGE plpgsql
      SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      BEGIN
        UPDATE review_offers SET state='revoked',reason='Submission withdrawn or editor changed'
        WHERE state IN ('pending','accepted') AND version_id IN(SELECT id FROM versions WHERE paper=NEW.id);
        RETURN NEW;
      END $$;
    CREATE TRIGGER close_offers AFTER UPDATE ON manuscripts FOR EACH ROW
      WHEN (OLD.editor_id IS DISTINCT FROM NEW.editor_id OR NEW.state='Withdrawn')
      EXECUTE FUNCTION close_case_offers();

    CREATE FUNCTION confirm_finding() RETURNS trigger LANGUAGE plpgsql
      SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      BEGIN
        INSERT INTO ranking_flags VALUES(NEW.version_id,NEW.reviewer,'confirmed_conflict') ON CONFLICT DO NOTHING;
        RETURN NEW;
      END $$;
    CREATE TRIGGER block_confirmed AFTER INSERT ON conflict_decisions FOR EACH ROW
      WHEN (NEW.result='confirm') EXECUTE FUNCTION confirm_finding();

    CREATE FUNCTION screening_affiliations(target uuid) RETURNS TABLE(reviewer uuid,affiliations jsonb)
      LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
      SELECT a.account,jsonb_agg(jsonb_build_object('name',i.name,'start',a.starts,'end',a.ends)
        ORDER BY i.id,a.starts)
      FROM affiliations a JOIN institutions i ON i.id=a.institution
      JOIN reviewer_profiles p ON p.account=a.account AND p.available
      WHERE a.starts<=current_date AND (a.ends IS NULL OR a.ends>=current_date)
        AND reviewer_name(a.account) IS NOT NULL AND EXISTS(
          SELECT FROM versions v JOIN manuscripts m ON v.paper=m.id WHERE v.id=target
          AND m.editor_id=principal() AND m.state='Extracted')
      GROUP BY a.account
      $$;
    """)
    for signature in (
        "offer_valid(uuid,text)",
        "reviewer_pdf(uuid,text)",
        "lock_review_capacity(uuid,uuid)",
        "retire_offers(text)",
        "screening_affiliations(uuid)",
    ):
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO peerlens_api")


def downgrade() -> None:
    op.execute("""
    DROP TRIGGER close_offers ON manuscripts;
    DELETE FROM review_activity WHERE id IN (SELECT id FROM review_offers);
    DROP TABLE review_offers,similarity_reports,comparison_sources,conflict_decisions,professional_links;
    DROP FUNCTION guard_offer(),synchronize_offer(),confirm_finding(),close_case_offers(),
      screening_affiliations(uuid),retire_offers(text),reviewer_pdf(uuid,text),
      offer_valid(uuid,text),eligibility_mark(uuid,uuid),lock_review_capacity(uuid,uuid);
    DELETE FROM notifications WHERE kind IN ('review_invited','review_changed');
    ALTER TABLE notifications DROP CONSTRAINT notifications_kind_check;
    ALTER TABLE notifications ADD CONSTRAINT notifications_kind_check
        CHECK(kind IN ('access_granted','password_changed'));
    """)
