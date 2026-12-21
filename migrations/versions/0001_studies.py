"""Create the frozen v1 schema with append-only row protection."""

import sqlalchemy as sa
from alembic import context, op

from smartsupply.database.schema_v1 import Base

revision = "0001"
down_revision = None


def upgrade() -> None:
    conn = op.get_bind()
    op.execute("""
        CREATE FUNCTION ss_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Immutable study evidence';
        END;
        $$
    """)
    for table in Base.metadata.sorted_tables:
        table.create(conn, checkfirst=False)
        op.execute(
            f'CREATE TRIGGER ss_guard BEFORE UPDATE OR DELETE ON "{table.name}" '
            "FOR EACH ROW EXECUTE FUNCTION ss_immutable()"
        )


def downgrade() -> None:
    if context.is_offline_mode():
        raise RuntimeError("An online data check is required for downgrade")
    conn = op.get_bind()
    if any(
        conn.scalar(sa.select(sa.select(t).exists()))
        for t in Base.metadata.sorted_tables
    ):
        raise RuntimeError("Refusing to downgrade populated study tables")
    for table in reversed(Base.metadata.sorted_tables):
        table.drop(conn)
    op.execute("DROP FUNCTION ss_immutable()")
