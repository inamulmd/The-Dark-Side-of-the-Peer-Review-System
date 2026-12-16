"""Restrict identity access after the authentication repository resolves the principal."""

from alembic import op

revision = "0002_identity_scope"
down_revision = "0001_accounts"


def upgrade() -> None:
    op.execute("""
    CREATE FUNCTION authenticating() RETURNS boolean LANGUAGE sql STABLE AS
      $$ SELECT principal() IS NULL AND acting_role()='authentication' $$;
    ALTER TABLE users ENABLE ROW LEVEL SECURITY;
    ALTER TABLE users FORCE ROW LEVEL SECURITY;
    CREATE POLICY account_scope ON users USING (
        authenticating() OR id=principal() OR acting_role()='admin'
    );
    ALTER TABLE credentials ENABLE ROW LEVEL SECURITY;
    ALTER TABLE credentials FORCE ROW LEVEL SECURITY;
    CREATE POLICY credential_scope ON credentials USING (
        authenticating() OR account=principal()
    );
    -- Administrators can revoke all sessions for another user, but cannot list their digests.
    CREATE FUNCTION revoke_for(target uuid) RETURNS void
      LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog,public AS $$
      BEGIN
        IF acting_role() IS DISTINCT FROM 'admin' OR principal() IS NULL OR principal()=target
           OR NOT EXISTS (SELECT FROM user_roles WHERE account=principal() AND role='admin') THEN
          RAISE insufficient_privilege;
        END IF;
        DELETE FROM credentials WHERE account=target;
      END;
      $$;
    REVOKE ALL ON FUNCTION revoke_for(uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION revoke_for(uuid) TO peerlens_api;
    ALTER POLICY read_grants ON user_roles USING (
      authenticating() OR account=principal() OR acting_role()='admin'
    );
    ALTER POLICY add_grant ON user_roles WITH CHECK (
        (authenticating() AND role='author' AND grantor IS NULL)
        OR (acting_role()='admin' AND grantor=principal() AND account<>principal())
    );
    """)


def downgrade() -> None:
    op.execute("""
    DROP FUNCTION revoke_for(uuid);
    ALTER POLICY read_grants ON user_roles USING (true);
    ALTER POLICY add_grant ON user_roles WITH CHECK (
        (role='author' AND grantor IS NULL)
        OR (acting_role()='admin' AND grantor=principal() AND account<>principal())
    );
    DROP POLICY credential_scope ON credentials;
    DROP POLICY account_scope ON users;
    ALTER TABLE credentials NO FORCE ROW LEVEL SECURITY;
    ALTER TABLE credentials DISABLE ROW LEVEL SECURITY;
    ALTER TABLE users NO FORCE ROW LEVEL SECURITY;
    ALTER TABLE users DISABLE ROW LEVEL SECURITY;
    DROP FUNCTION authenticating();
    """)
