"""One transaction per release. No overwrite or partial success."""

from collections import Counter
from itertools import batched

from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session

from .evidence import Release
from .schema_v1 import TABLES, Snapshot


def persist(session: Session, release: Release) -> dict:
    """Caller owns the transaction. Serialize writers across identical imports."""
    session.execute(select(func.pg_advisory_xact_lock(817042)))
    key = release.key
    current = session.get(Snapshot, key)
    meta = release.snapshot()
    if current and current.fingerprint != meta["fingerprint"]:
        raise ValueError("Snapshot identifier already bound to different inputs")
    counts: Counter[str] = Counter(snapshots=1)
    if not current:
        session.execute(insert(Snapshot.__table__), [dict(snapshot=key, **meta)])
        for name, group in release.groups:
            table = TABLES[name].__table__
            for batch in batched(group, 1000):
                session.execute(insert(table), [dict(snapshot=key, **r) for r in batch])
                counts[name] += len(batch)
    else:
        for name, model in TABLES.items():
            counts[name] = session.scalar(
                select(func.count()).select_from(model).where(model.snapshot == key)
            )
    return dict(
        snapshot=key,
        inserted={} if current else dict(counts),
        unchanged=dict(counts) if current else {},
        updated=0,
        rejected=0,
    )
