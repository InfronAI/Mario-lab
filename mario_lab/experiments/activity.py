"""Persist lifecycle and progress messages for CLI training and evaluation jobs."""

import json
import os
import sqlite3
import sys
from contextlib import closing, contextmanager
from time import time
from uuid import uuid4

from mario_lab.paths import PROJECT_ROOT

HISTORY = PROJECT_ROOT / "runs/experiment-history.sqlite3"
SESSION = "MARIO_LAB_EXPERIMENT_SESSION"


def write(database, statement, args):
    with closing(sqlite3.connect(database, timeout=10)) as conn, conn:
        conn.execute(statement, args)


@contextmanager
def track(command, args, database=HISTORY):
    run = uuid4().hex
    try:
        database.parent.mkdir(exist_ok=True, parents=True)
        with closing(sqlite3.connect(database, timeout=10)) as conn, conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY, command TEXT, arguments TEXT, pid INTEGER,
                    started REAL, ended REAL, status TEXT, error TEXT
                );
                CREATE TABLE IF NOT EXISTS events (job TEXT, recorded REAL, message TEXT);
                CREATE INDEX IF NOT EXISTS events_by_job ON events(job, recorded);
            """)
            conn.execute(
                "INSERT INTO jobs VALUES(?,?,?,?,?,NULL,'running',NULL)",
                (run, command, json.dumps(args), os.getpid(), time()),
            )
    except (OSError, sqlite3.Error) as exc:
        print(f"Experiment history unavailable: {exc}", file=sys.stderr)
        yield
        return
    previous = os.environ.get(SESSION)
    os.environ[SESSION] = json.dumps([str(database.resolve()), run])
    status, error = "completed", None
    try:
        yield
    except BaseException as exc:
        if isinstance(exc, KeyboardInterrupt):
            status = "interrupted"
        elif not isinstance(exc, SystemExit) or exc.code not in (None, 0):
            status = "failed"
        error = str(exc) if status == "failed" else None
        raise
    finally:
        if previous is None:
            os.environ.pop(SESSION, None)
        else:
            os.environ[SESSION] = previous
        try:
            write(
                database,
                "UPDATE jobs SET ended=?,status=?,error=? WHERE id=?",
                (time(), status, error, run),
            )
        except sqlite3.Error as exc:
            print(f"Could not finalize experiment history: {exc}", file=sys.stderr)


def record(message):
    session = os.environ.get(SESSION)
    if session:
        try:
            database, job = json.loads(session)
            write(database, "INSERT INTO events VALUES(?,?,?)", (job, time(), message))
        except (sqlite3.Error, ValueError) as exc:
            print(f"Could not record experiment progress: {exc}", file=sys.stderr)


def report_progress(*values, flush=True):
    print(*values, flush=flush)
    record(" ".join(map(str, values)))


def activity(database, selected=None):
    if not database.is_file():
        return {"jobs": [], "events": []}
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        # During database creation, a reader can arrive before the schema commits.
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='events'").fetchone():
            return {"jobs": [], "events": []}
        jobs = [dict(row) for row in conn.execute("SELECT * FROM jobs ORDER BY started DESC")]
        for job in jobs:
            job["arguments"] = json.loads(job["arguments"])
            if job["status"] == "running" and os.name == "posix":
                try:
                    os.kill(job["pid"], 0)
                except ProcessLookupError:
                    job["status"] = "interrupted"
                except PermissionError:
                    pass
        key = selected or (jobs[0]["id"] if jobs else "")
        events = [
            dict(row)
            for row in conn.execute(
                "SELECT recorded,message FROM events WHERE job=? ORDER BY recorded DESC,rowid DESC LIMIT 100",
                (key,),
            )
        ]
        return {"jobs": jobs, "selected": key, "events": events}
