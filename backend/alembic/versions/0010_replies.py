"""Point-by-point responses follow the same access rules as draft letters."""

from alembic import op

revision = "0010_replies"
down_revision = "0009_editorial"


def upgrade() -> None:
    op.execute("""
    ALTER TABLE revision_responses ADD COLUMN replies jsonb NOT NULL DEFAULT '[]'
      CHECK(jsonb_typeof(replies)='array');
    GRANT UPDATE(replies) ON revision_responses TO peerlens_api;
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE revision_responses DROP COLUMN replies")
