"""Install the schema and grant only the operations used by each adapter."""

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from smartsupply.database.schema_v1 import TABLES
from smartsupply.database.settings import Settings, connect


def main() -> None:
    engine = connect(Settings())
    try:
        with engine.begin() as conn:
            conn.execute(text("SELECT pg_advisory_xact_lock(817042)"))
            config = Config("alembic.ini")
            config.attributes["connection"] = conn
            command.upgrade(config, "head")
            names = ", ".join(conn.dialect.identifier_preparer.quote(t) for t in TABLES)
            conn.exec_driver_sql(f"GRANT SELECT ON {names} TO ss_reader, ss_import")
            conn.exec_driver_sql(f"GRANT INSERT ON {names} TO ss_import")
            conn.exec_driver_sql("GRANT SELECT ON alembic_version TO ss_reader")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
