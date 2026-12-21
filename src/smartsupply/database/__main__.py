"""Stream a checked local release into a migrated development database."""

import argparse
import json
from pathlib import Path

from .evidence import Release, audit, demo, historical


def store(release: Release) -> dict:
    from sqlalchemy.exc import SQLAlchemyError
    from sqlalchemy.orm import Session

    from .ingest import persist
    from .settings import Settings, connect

    config = Settings()
    if config.snapshot != release.key:
        raise ValueError("Select the matching SS_SNAPSHOT before import")
    engine = connect(config)
    try:
        with Session(engine) as session, session.begin():
            return persist(session, release)
    except SQLAlchemyError as exc:
        raise ValueError(
            "Database import failed. Check connection and migration."
        ) from exc
    finally:
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("audit", "import"))
    parser.add_argument("source", choices=("demo", "uci-v2"))
    args = parser.parse_args()
    try:
        release = demo() if args.source == "demo" else historical(Path("data"))
        result = audit(release) if args.action == "audit" else store(release)
    except (ValueError, KeyError, OSError, ArithmeticError, ImportError) as exc:
        result = {
            "rejected_batches": 1,
            "updated": 0,
            "inserted": 0,
            "error": type(exc).__name__,
        }
        print(json.dumps(result))
        parser.error(
            "Release rejected. Check files, settings, dependencies and schema."
        )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
