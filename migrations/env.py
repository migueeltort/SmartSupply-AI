"""Migrations always target PostgreSQL. Integration tests supply a transaction."""

from alembic import context
from sqlalchemy import Connection

from smartsupply.database.schema_v1 import Base
from smartsupply.database.settings import Settings, connect


def migrate(conn: Connection) -> None:
    if conn.dialect.name != "postgresql":
        raise RuntimeError("PostgreSQL required")
    context.configure(connection=conn, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(
        dialect_name="postgresql", target_metadata=Base.metadata, literal_binds=True
    )
    with context.begin_transaction():
        context.run_migrations()
elif "connection" in context.config.attributes:
    migrate(context.config.attributes["connection"])
else:
    engine = connect(Settings())
    try:
        with engine.connect() as conn:
            migrate(conn)
    finally:
        engine.dispose()
