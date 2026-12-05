"""Atomic per-batch snapshots shared by the detector trainer and the local dashboard."""

import json
import sqlite3
from contextlib import closing

FILENAME = "batches.sqlite3"


class BatchHistory:
    def __init__(self, directory, first_epoch):
        self.db = sqlite3.connect(directory / FILENAME)
        with self.db:
            self.db.execute("""
                CREATE TABLE IF NOT EXISTS batches (
                    id INTEGER PRIMARY KEY, epoch INTEGER NOT NULL, batch INTEGER NOT NULL,
                    sample TEXT NOT NULL, UNIQUE(epoch, batch)
                )
            """)
            # A resumed checkpoint replays any later batches left by an interrupted epoch.
            self.db.execute("DELETE FROM batches WHERE epoch >= ?", (first_epoch,))

    def append(self, sample):
        with self.db:
            self.db.execute(
                "INSERT INTO batches(epoch, batch, sample) VALUES (?, ?, ?)",
                (sample["epoch"], sample["batch"], json.dumps(sample, allow_nan=False)),
            )

    def close(self):
        self.db.close()


def batch_snapshot(directory, index=None):
    path = directory / FILENAME
    if not path.is_file():
        return None
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='batches' AND type='table'"
        ).fetchone():
            return None
        latest = db.execute("SELECT id FROM batches ORDER BY id DESC LIMIT 1").fetchone()
        if latest is None:
            return None
        last = latest[0]
        selected = last if index is None else min(max(1, index), last)
        row = db.execute("SELECT sample FROM batches WHERE id=?", (selected,)).fetchone()
        return {"last": last, "index": selected, "sample": json.loads(row[0])}
