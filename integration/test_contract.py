"""Offline PostgreSQL dialect checks. These do not connect to a server."""

from io import StringIO
from unittest.mock import Mock

import pytest
from alembic import command
from alembic.config import Config
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session

from smartsupply.database.evidence import demo
from smartsupply.database.repository import Repository
from smartsupply.database.schema_v1 import TABLES
from smartsupply.database.settings import Settings, connect
from smartsupply.forecasting.series import ORIGINS


def test_offline_migration_and_mapping() -> None:
    sql = StringIO()
    config = Config("alembic.ini", output_buffer=sql)
    command.upgrade(config, "head", sql=True)
    ddl = sql.getvalue()
    assert ddl.count("CREATE TRIGGER ss_guard") == len(TABLES)
    for name, group in demo().groups:
        assert f"CREATE TABLE {name} (" in ddl
        for row in group:
            assert set(row) | {"snapshot"} == set(TABLES[name].__table__.c.keys())
    with pytest.raises(RuntimeError, match="online"):
        command.downgrade(config, "0001:base", sql=True)


def test_settings_are_local_and_redacted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SS_DB_PASSWORD", "private_marker")
    cfg = Settings(_env_file=None)
    engine = connect(cfg)
    assert engine.dialect.name == "postgresql"
    assert "private_marker" not in repr(cfg) + repr(engine)
    engine.dispose()
    with pytest.raises(ValidationError):
        Settings(_env_file=None, db_host="external.example")


def test_bound_prefix_for_sales_and_catalog() -> None:
    db = Mock(spec=Session)
    db.execute.return_value = [(ORIGINS[0], 5)]
    db.scalars.return_value = [ORIGINS[0]]
    repo = Repository(db, "demo")
    x = repo.signal("10001", ORIGINS[0])
    assert x is not None and x.forecast == 35
    for stmt in (db.execute.call_args.args[0], db.scalars.call_args.args[0]):
        query = stmt.compile(dialect=postgresql.dialect())
        assert "BETWEEN" in str(query) and ORIGINS[0] in query.params.values()
        assert "demo" in query.params.values() and "10001" not in str(query)
