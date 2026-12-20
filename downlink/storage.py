import json
import sqlite3
from datetime import datetime
from pathlib import Path

from .catalog import VERSION


class Store:
    def __init__(self, path):
        path = Path(path)
        self.root = path.parent
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS jobs(
              id INTEGER PRIMARY KEY, title TEXT, mode TEXT, folder TEXT, status TEXT,
              created TEXT, snapshot TEXT, engine TEXT, files TEXT DEFAULT '[]');
            CREATE TABLE IF NOT EXISTS profiles(name TEXT PRIMARY KEY, settings TEXT);
            UPDATE jobs SET status='Interrupted' WHERE status IN ('Queued','Running');
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);
            CREATE TABLE IF NOT EXISTS feeds(id TEXT PRIMARY KEY,data TEXT);
            PRAGMA user_version=3;
        """)

    def get(self, key, default):
        r = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r[0] if r else default

    def set(self, key, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, value))

    def enqueue(self, job):
        return self.enqueue_many([job])[0]

    def enqueue_many(self, jobs):
        with self.db:
            return [
                self.db.execute(
                    "INSERT INTO jobs(title,mode,folder,status,created,snapshot,engine) VALUES(?,?,?,?,?,?,?)",
                    (
                        job.title(),
                        job.mode,
                        job.folder,
                        "Queued",
                        datetime.now().strftime("%Y-%m-%d %H:%M"),
                        json.dumps(job.snapshot()),
                        VERSION,
                    ),
                ).lastrowid
                for job in jobs
            ]

    def update(self, key, status, files):
        with self.db:
            self.db.execute(
                "UPDATE jobs SET status=?, files=? WHERE id=?", (status, json.dumps(files), key)
            )

    def history(self):
        return self.db.execute(
            "SELECT * FROM jobs WHERE status NOT IN ('Queued','Running') ORDER BY id DESC"
        ).fetchall()

    def clear(self):
        with self.db:
            self.db.execute("DELETE FROM jobs WHERE status NOT IN ('Queued','Running')")

    def save(self, name, job):
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO profiles VALUES(?,?)", (name, json.dumps(job.profile()))
            )

    def profiles(self):
        return {
            r["name"]: json.loads(r["settings"])
            for r in self.db.execute("SELECT * FROM profiles ORDER BY name COLLATE NOCASE")
        }

    def delete(self, name):
        with self.db:
            self.db.execute("DELETE FROM profiles WHERE name=?", (name,))

    def export(self, filename):
        with self.db:
            self.db.execute(
                "INSERT INTO jobs(title,mode,folder,status,created,snapshot,engine,files) VALUES(?,?,?,?,?,?,?,?)",
                (
                    "Local file",
                    "Export",
                    str(Path(filename).parent),
                    "Completed",
                    datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "null",
                    "FFmpeg",
                    json.dumps([filename]),
                ),
            )

    def feeds(self):
        return [json.loads(r["data"]) for r in self.db.execute("SELECT data FROM feeds ORDER BY rowid")]

    def save_feed(self, feed):
        with self.db:
            self.db.execute(
                "INSERT INTO feeds VALUES(?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data",
                (feed["id"], json.dumps(feed)),
            )

    def remove_feed(self, uid):
        with self.db:
            self.db.execute("DELETE FROM feeds WHERE id=?", (uid,))
