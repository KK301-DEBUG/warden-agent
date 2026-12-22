import json
import sqlite3
import threading
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(
  id TEXT PRIMARY KEY, task TEXT, repo TEXT, model TEXT, status TEXT, summary TEXT,
  steps INT, input_tokens INT, output_tokens INT, cost_usd REAL, duration_s REAL,
  diff TEXT, created REAL);
CREATE TABLE IF NOT EXISTS events(run_id TEXT, ts REAL, type TEXT, payload TEXT);
CREATE INDEX IF NOT EXISTS idx_events_run ON events(run_id);
"""


class TraceStore:
    def __init__(self, path: str = "traces.db"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        with self.lock:
            self.db.executescript(SCHEMA)

    def start_run(self, run_id, task, repo, model):
        with self.lock:
            self.db.execute("INSERT INTO runs(id, task, repo, model, status, created) VALUES (?,?,?,?,?,?)",
                            (run_id, task, repo, model, "running", time.time()))
            self.db.commit()

    def log_event(self, run_id, event: dict):
        with self.lock:
            self.db.execute("INSERT INTO events VALUES (?,?,?,?)",
                            (run_id, event.get("ts", time.time()), event["type"],
                             json.dumps(event, default=str)))
            self.db.commit()

    def finish_run(self, run_id, r):
        with self.lock:
            self.db.execute(
                "UPDATE runs SET status=?, summary=?, steps=?, input_tokens=?, output_tokens=?, "
                "cost_usd=?, duration_s=?, diff=? WHERE id=?",
                (r.status, r.summary, r.steps, r.input_tokens, r.output_tokens,
                 r.cost_usd, r.duration_s, r.diff, run_id))
            self.db.commit()

    def list_runs(self, limit=50):
        with self.lock:
            rows = self.db.execute("SELECT id, task, model, status, steps, cost_usd, duration_s, created "
                                   "FROM runs ORDER BY created DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def get_run(self, run_id):
        with self.lock:
            run = self.db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
            events = self.db.execute("SELECT payload FROM events WHERE run_id=? ORDER BY ts",
                                     (run_id,)).fetchall()
        if not run:
            return None
        return {**dict(run), "events": [json.loads(e["payload"]) for e in events]}
