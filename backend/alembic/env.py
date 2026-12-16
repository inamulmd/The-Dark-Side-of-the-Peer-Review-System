from sqlalchemy import create_engine, pool

from alembic import context
from app.config import settings

engine = create_engine(
    settings().url(migration=True), poolclass=pool.NullPool, hide_parameters=True
)
with engine.connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
