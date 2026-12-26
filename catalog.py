"""A service catalog for trusted local callers. No network or external packages."""
import argparse
import json
import re
import sqlite3
import time
from contextlib import closing

ROLES = {
    "reader": {"list", "stale"},
    "operator": {"list", "stale", "check"},
    "owner": {"list", "stale", "check", "register", "history"},
}


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS services(
            name TEXT PRIMARY KEY, team TEXT NOT NULL,
            ttl INTEGER NOT NULL CHECK(ttl > 0)
        );
        CREATE TABLE IF NOT EXISTS events(
            id INTEGER PRIMARY KEY, name TEXT NOT NULL REFERENCES services(name),
            at INTEGER NOT NULL, role TEXT NOT NULL, action TEXT NOT NULL,
            detail TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS recent ON events(name, action, at DESC, id DESC);
    """)
    return db


def label(value):
    if not isinstance(value, str) or not re.fullmatch("[a-z][a-z0-9-]{0,47}", value):
        raise ValueError("Use a short lowercase service or team slug.")
    return value


def run(db, role, action, *, name=None, team=None, ttl=None, status=None, now=None):
    if action not in ROLES.get(role, ()):
        raise PermissionError("Role does not allow this operation.")
    now = int(time.time()) if now is None else now
    if action == "history":
        return [dict(r) for r in db.execute("SELECT * FROM events ORDER BY id")]
    if action in ("list", "stale"):
        rows = db.execute("""
            SELECT s.*, e.at AS checked, COALESCE(e.detail, 'unknown') AS status,
                   (e.at IS NULL OR e.at + s.ttl <= ?) AS stale
            FROM services s LEFT JOIN events e ON e.id = (
                SELECT id FROM events WHERE name=s.name AND action='check'
                ORDER BY at DESC, id DESC LIMIT 1
            ) ORDER BY s.name
        """, (now,))
        return [dict(r, stale=bool(r["stale"])) for r in rows
                if action == "list" or r["stale"]]

    label(name)
    with db:
        if action == "register":
            label(team)
            if type(ttl) is not int or not 1 <= ttl <= 31536000:
                raise ValueError("Set a lifetime between one second and one year.")
            db.execute("INSERT INTO services VALUES (?, ?, ?)", (name, team, ttl))
            detail = f"{team} ({ttl}s)"
        else:
            if status not in ("ok", "degraded", "down"):
                raise ValueError("Unknown status.")
            detail = status
        db.execute("INSERT INTO events(name, at, role, action, detail) VALUES (?,?,?,?,?)",
                   (name, now, role, action, detail))
    return {"service": name, "event": action, "detail": detail}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="catalog.sqlite")
    parser.add_argument("--role", choices=ROLES, default="reader")
    commands = parser.add_subparsers(dest="action", required=True)
    register = commands.add_parser("register")
    register.add_argument("name")
    register.add_argument("team")
    register.add_argument("ttl", type=int, help="seconds before a check becomes stale")
    check = commands.add_parser("check")
    check.add_argument("name")
    check.add_argument("status", choices=["ok", "degraded", "down"])
    for action in ("list", "stale", "history"):
        commands.add_parser(action)
    args = vars(parser.parse_args())
    try:
        with closing(connect(args.pop("db"))) as db:
            print(json.dumps(run(db, **args), indent=2))
    except (ValueError, PermissionError, sqlite3.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
