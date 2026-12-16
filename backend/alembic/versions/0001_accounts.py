"""Accounts, grants, role-scoped notifications and private academic profiles."""

from sqlalchemy import text

from alembic import op
from app.config import settings

revision = "0001_accounts"
down_revision = None


def upgrade() -> None:
    conn = op.get_bind()
    if not conn.scalar(text("SELECT 1 FROM pg_roles WHERE rolname='peerlens_api'")):
        # PostgreSQL CREATE ROLE requires a literal. Quote it on the server.
        quoted = conn.scalar(
            text("SELECT quote_literal(CAST(:pw AS text))"),
            {"pw": settings().peerlens_password.get_secret_value()},
        )
        conn.exec_driver_sql(
            f"CREATE ROLE peerlens_api LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD {quoted}"
        )
    op.execute("""
    CREATE EXTENSION IF NOT EXISTS vector;
    REVOKE CREATE ON SCHEMA public FROM PUBLIC;
    CREATE TABLE users (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        email text NOT NULL UNIQUE CHECK(email = lower(email)),
        display_name text NOT NULL CHECK(length(trim(display_name)) BETWEEN 1 AND 100),
        password_hash text NOT NULL,
        status text NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','active','disabled')),
        verified_at timestamptz,
        revision int NOT NULL DEFAULT 1,
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now(),
        CHECK(status <> 'active' OR verified_at IS NOT NULL)
    );
    CREATE TABLE roles (code text PRIMARY KEY);
    INSERT INTO roles VALUES ('author'),('reviewer'),('editor'),('admin');
    CREATE TABLE user_roles (
        account uuid REFERENCES users NOT NULL,
        role text REFERENCES roles NOT NULL,
        grantor uuid REFERENCES users,
        created_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY(account,role)
    );
    CREATE TABLE credentials (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        account uuid NOT NULL REFERENCES users,
        digest bytea NOT NULL UNIQUE CHECK (octet_length(digest)=32),
        purpose text NOT NULL CHECK(purpose IN ('verify','session','reset')),
        active_role text REFERENCES roles,
        created_at timestamptz NOT NULL DEFAULT now(),
        expires timestamptz NOT NULL CHECK(expires>created_at),
        CHECK((purpose='session')=(active_role IS NOT NULL))
    );
    CREATE INDEX credentials_account ON credentials(account,purpose);
    CREATE INDEX credentials_expiry ON credentials(expires);
    CREATE TABLE profiles (
        account uuid PRIMARY KEY REFERENCES users,
        bio text NOT NULL DEFAULT '' CHECK(length(bio)<=1200)
    );
    CREATE TABLE institutions (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        name text NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 160)
    );
    CREATE UNIQUE INDEX institution_name ON institutions(lower(name));
    CREATE TABLE affiliations (
        account uuid REFERENCES users NOT NULL,
        institution uuid REFERENCES institutions NOT NULL,
        starts date NOT NULL,
        ends date CHECK(ends>=starts),
        PRIMARY KEY(account,institution,starts)
    );
    CREATE INDEX institution_affiliations ON affiliations(institution);
    CREATE TABLE domains (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        name text NOT NULL UNIQUE,
        active boolean NOT NULL DEFAULT true
    );
    INSERT INTO domains(name) VALUES ('Artificial Intelligence'),('Machine Learning'),
        ('Deep Learning'),('Computer Vision'),('Natural Language Processing'),
        ('Data Science'),('Cloud Computing'),('Cybersecurity'),('Software Engineering'),
        ('Internet of Things'),('Computer Networks'),('Database Systems');
    CREATE TABLE interests (
        account uuid REFERENCES users NOT NULL,
        domain uuid REFERENCES domains NOT NULL,
        PRIMARY KEY(account,domain)
    );
    CREATE TABLE notifications (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        account uuid NOT NULL REFERENCES users,
        role text NOT NULL REFERENCES roles,
        kind text NOT NULL CHECK(kind IN ('access_granted','password_changed')),
        created_at timestamptz NOT NULL DEFAULT now(),
        read_at timestamptz
    );
    CREATE INDEX inbox ON notifications(account,role,created_at DESC);
    CREATE TABLE audit (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        actor uuid REFERENCES users,
        action text NOT NULL,
        subject uuid REFERENCES users,
        detail text,
        created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE INDEX audit_time ON audit(created_at DESC);
    CREATE TABLE limits (
        bucket text PRIMARY KEY,
        hits int NOT NULL,
        until_at timestamptz NOT NULL
    );

    -- The authentication repository resolves a credential and sets transaction-local context.
    -- Fail closed when no context exists, including a connection returned to the pool.
    CREATE FUNCTION principal() RETURNS uuid LANGUAGE sql STABLE AS
      $$ SELECT nullif(current_setting('app.account',true),'')::uuid $$;
    CREATE FUNCTION acting_role() RETURNS text LANGUAGE sql STABLE AS
      $$ SELECT nullif(current_setting('app.role',true),'') $$;
    ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
    ALTER TABLE notifications FORCE ROW LEVEL SECURITY;
    CREATE POLICY own_notices ON notifications FOR SELECT
      USING (account=principal() AND role=acting_role());
    CREATE POLICY mark_notice ON notifications FOR UPDATE
      USING (account=principal() AND role=acting_role());
    CREATE POLICY deliver_notice ON notifications FOR INSERT WITH CHECK (true);
    ALTER TABLE audit ENABLE ROW LEVEL SECURITY;
    ALTER TABLE audit FORCE ROW LEVEL SECURITY;
    CREATE POLICY record_event ON audit FOR INSERT WITH CHECK (true);
    CREATE POLICY inspect_events ON audit FOR SELECT USING (acting_role()='admin');

    ALTER TABLE user_roles ENABLE ROW LEVEL SECURITY;
    ALTER TABLE user_roles FORCE ROW LEVEL SECURITY;
    CREATE POLICY read_grants ON user_roles FOR SELECT USING (true);
    CREATE POLICY add_grant ON user_roles FOR INSERT WITH CHECK (
        (role='author' AND grantor IS NULL)
        OR (acting_role()='admin' AND grantor=principal() AND account<>principal())
    );
    CREATE POLICY remove_grant ON user_roles FOR DELETE
      USING (acting_role()='admin' AND account<>principal() AND role<>'author');
    GRANT SELECT ON roles,domains,users,user_roles,institutions TO peerlens_api;
    GRANT INSERT ON institutions,users,user_roles,notifications,audit TO peerlens_api;
    GRANT UPDATE (display_name,password_hash,status,verified_at,revision,updated_at) ON users TO peerlens_api;
    GRANT UPDATE (read_at) ON notifications TO peerlens_api;
    GRANT SELECT ON notifications,audit TO peerlens_api;
    GRANT DELETE ON user_roles TO peerlens_api;
    GRANT SELECT,INSERT,DELETE ON credentials TO peerlens_api;
    GRANT SELECT,INSERT,UPDATE,DELETE ON limits TO peerlens_api;
    """)
    for table in ("profiles", "interests", "affiliations"):
        op.execute(f"""
          ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
          ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
          CREATE POLICY personal ON {table} USING(account=principal()) WITH CHECK(account=principal());
          GRANT SELECT,INSERT,UPDATE,DELETE ON {table} TO peerlens_api;
        """)


def downgrade() -> None:
    op.execute("""
    DROP TABLE notifications,interests,affiliations,profiles,institutions,domains,
        credentials,user_roles,roles,audit,limits,users;
    DROP FUNCTION principal(),acting_role();
    """)
