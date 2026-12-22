# Local infrastructure

See the [container runbook](../docs/containers.md) for the demo, historical
overlay, role bootstrap, backup, rollback and release gates. The database
bootstrap runs only on a fresh PostgreSQL volume. Alembic owns the schema.
No cloud resources or deployment credentials are required.
