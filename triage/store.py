"""SQLite storage and the SQL behind the report."""
import sqlite3
from dataclasses import astuple

SCHEMA = """
CREATE TABLE drives (
    id TEXT PRIMARY KEY, seconds REAL NOT NULL, engaged_seconds REAL NOT NULL);
CREATE TABLE skipped (id TEXT PRIMARY KEY, reason TEXT NOT NULL);
CREATE TABLE samples (
    drive_id TEXT NOT NULL REFERENCES drives(id), t REAL NOT NULL,
    speed REAL, accel REAL, steering_angle REAL, engaged INTEGER,
    driver_touch INTEGER, lat_wanted REAL, lat_actual REAL,
    PRIMARY KEY (drive_id, t)) WITHOUT ROWID;
CREATE TABLE events (
    id INTEGER PRIMARY KEY, drive_id TEXT NOT NULL REFERENCES drives(id),
    kind TEXT NOT NULL, start_t REAL NOT NULL, end_t REAL NOT NULL,
    peak REAL NOT NULL, suggested_cause TEXT NOT NULL, evidence TEXT NOT NULL,
    priority INTEGER NOT NULL, reviewed_cause TEXT, comment TEXT);
"""

TOP_ISSUES = """
WITH grouped AS (
    SELECT kind, suggested_cause, MIN(priority) AS priority,
           COUNT(*) AS events, COUNT(DISTINCT drive_id) AS drives
    FROM events GROUP BY kind, suggested_cause),
examples AS (
    SELECT id, kind, suggested_cause, ROW_NUMBER() OVER (
        PARTITION BY kind, suggested_cause
        ORDER BY priority, ABS(peak) DESC, id) AS place
    FROM events)
SELECT g.kind, g.suggested_cause, g.priority, g.events, g.drives,
       ROUND(100.0 * g.events / SUM(g.events) OVER (), 1) AS share,
       e.id AS example_id
FROM grouped g JOIN examples e
  ON e.kind = g.kind AND e.suggested_cause = g.suggested_cause AND e.place = 1
ORDER BY g.priority, g.events DESC, g.kind, g.suggested_cause
"""


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def create(db):
    db.executescript(SCHEMA)


def add_drive(db, drive_id, samples, events):
    """events: list of (Event, Cause, priority)."""
    steps = [b.t - a.t for a, b in zip(samples, samples[1:])]
    engaged = sum(step for step, s in zip(steps, samples) if s.engaged)
    db.execute("INSERT INTO drives VALUES (?, ?, ?)", (drive_id, sum(steps), engaged))
    db.executemany("INSERT INTO samples VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   [(drive_id, *astuple(s)) for s in samples])
    db.executemany(
        "INSERT INTO events (drive_id, kind, start_t, end_t, peak, suggested_cause,"
        " evidence, priority) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [(drive_id, e.kind, samples[e.first].t, samples[e.last].t, e.peak,
          c.label, c.evidence, p) for e, c, p in events])


def add_skipped(db, drive_id, reason):
    db.execute("INSERT INTO skipped VALUES (?, ?)", (drive_id, reason))


def top_issues(db):
    return db.execute(TOP_ISSUES).fetchall()


def totals(db):
    return db.execute(
        "SELECT (SELECT COUNT(*) FROM drives) AS drives,"
        " (SELECT COUNT(*) FROM skipped) AS skipped,"
        " (SELECT COALESCE(SUM(engaged_seconds), 0) / 3600 FROM drives) AS engaged_hours,"
        " COUNT(*) AS events, COUNT(reviewed_cause) AS reviewed,"
        " COALESCE(SUM(reviewed_cause = suggested_cause), 0) AS agreed,"
        " COALESCE(SUM(suggested_cause LIKE 'unexplained%'), 0) AS unexplained FROM events"
    ).fetchone()


def get_event(db, event_id):
    return db.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()


def samples_around(db, event, margin=2.0):
    return db.execute(
        "SELECT * FROM samples WHERE drive_id = ? AND t BETWEEN ? AND ? ORDER BY t",
        (event["drive_id"], event["start_t"] - margin, event["end_t"] + margin)).fetchall()


def review(db, event_id, cause, comment=""):
    """Save a person's decision. Returns False if the event does not exist."""
    with db:
        return db.execute(
            "UPDATE events SET reviewed_cause = ?, comment = ? WHERE id = ?",
            (cause, comment, event_id)).rowcount == 1
