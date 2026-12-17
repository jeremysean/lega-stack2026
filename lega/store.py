"""Readings on disk (plan item 4, #31). Off unless LEGA_DB names a file.

SQLite in WAL mode. A capture that is retried has the same key, so it overwrites its row. The
table is plain SQLAlchemy, so production can point the same model at PostgreSQL. The upsert then
takes `insert` from that dialect.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    delete,
    event,
)
from sqlalchemy.dialects.sqlite import insert

from .models import Reading

KEY = ("vehicle_id", "trip_id", "trip_started_at", "stop_sequence", "phase")
# The simulator writes about 4 million rows a day, so only the latest hours stay on the small demo disk.
KEEP = timedelta(hours=6)
PRUNE_EVERY = timedelta(minutes=1)

metadata = MetaData()
# The columns are the fields of models.Reading plus stored_at. Times are UTC.
readings = Table(
    "readings",
    metadata,
    Column("vehicle_id", String, primary_key=True),
    Column("trip_id", String, primary_key=True),
    Column("trip_started_at", DateTime(timezone=True), primary_key=True),
    Column("stop_sequence", Integer, primary_key=True),
    Column("phase", String, primary_key=True),
    Column("stop_id", String, nullable=False),
    Column("passengers", Integer, nullable=False),
    Column("load_factor", Float, nullable=False),
    Column("level", String, nullable=False),
    Column("areas", JSON, nullable=False),
    Column("tier", String, nullable=False),
    Column("confidence", String, nullable=False),
    Column("model_version", String),
    Column("profile_version", String),
    Column("measured_at", DateTime(timezone=True), nullable=False),
    Column("simulated", Boolean, nullable=False),
    Column("stored_at", DateTime(timezone=True), nullable=False, index=True),
)


class Store:
    def __init__(self, path: str | Path):
        self.engine = create_engine(f"sqlite:///{path}")
        event.listen(self.engine, "connect", _wal)
        metadata.create_all(self.engine)
        self.pruned_at = datetime.min.replace(tzinfo=timezone.utc)

    def save(self, batch: list[Reading], now: datetime | None = None) -> None:
        """Insert or overwrite the readings in one transaction, and drop rows older than KEEP."""
        now = now or datetime.now(timezone.utc)
        upsert = insert(readings)
        upsert = upsert.on_conflict_do_update(
            index_elements=KEY,
            set_={c.name: upsert.excluded[c.name] for c in readings.c if c.name not in KEY},
        )
        with self.engine.begin() as db:
            if batch:
                db.execute(upsert, [r.model_dump() | {"stored_at": now} for r in batch])
            if now - self.pruned_at >= PRUNE_EVERY:
                db.execute(delete(readings).where(readings.c.stored_at < now - KEEP))
                self.pruned_at = now


def _wal(connection, _record) -> None:
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA synchronous=NORMAL")
