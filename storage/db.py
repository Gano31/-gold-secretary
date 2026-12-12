# SQLite
import sqlite3
import threading
import time
from dataclasses import dataclass

SCHEMA = """
CREATE TABLE IF NOT EXISTS chats (
    chat_id    INTEGER PRIMARY KEY,
    first_seen REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    chat_id      INTEGER PRIMARY KEY,
    name         TEXT    NOT NULL DEFAULT '',
    status       TEXT    NOT NULL CHECK (status IN ('pending', 'approved', 'blocked')),
    requested_at REAL    NOT NULL,
    decided_at   REAL
);
CREATE TABLE IF NOT EXISTS alerts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id       INTEGER NOT NULL,
    level         REAL    NOT NULL,
    side          TEXT    NOT NULL CHECK (side IN ('up', 'down')),
    near_dollars  REAL    NOT NULL DEFAULT 0,
    near_sent     INTEGER NOT NULL DEFAULT 0,
    label         TEXT    NOT NULL DEFAULT '',
    status        TEXT    NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'fired')),
    created_at    REAL    NOT NULL,
    created_price REAL    NOT NULL,
    fired_at      REAL,
    fired_price   REAL
);
CREATE INDEX IF NOT EXISTS idx_alerts_status ON alerts(status);
CREATE TABLE IF NOT EXISTS news_sent (
    event_id TEXT    NOT NULL,
    kind     TEXT    NOT NULL,
    chat_id  INTEGER NOT NULL,
    sent_at  REAL    NOT NULL,
    PRIMARY KEY (event_id, kind, chat_id)
);
CREATE TABLE IF NOT EXISTS metrics (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    ts    REAL NOT NULL,
    name  TEXT NOT NULL,
    value REAL NOT NULL,
    note  TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_metrics_name_ts ON metrics(name, ts);
"""


@dataclass(frozen=True)
class Alert:
    id: int
    chat_id: int
    level: float
    side: str
    near_dollars: float
    near_sent: bool
    label: str
    status: str
    created_price: float


def _to_alert(row):
    return Alert(id=row["id"], chat_id=row["chat_id"], level=row["level"], side=row["side"],
                 near_dollars=row["near_dollars"], near_sent=bool(row["near_sent"]),
                 label=row["label"], status=row["status"], created_price=row["created_price"])


class Database:
    def __init__(self, path):
        self._lock = threading.RLock()  # ใช้จากหลายเธรด
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA busy_timeout = 5000")
            self._conn.execute("PRAGMA journal_mode = WAL")
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    def close(self):
        with self._lock:
            self._conn.close()

    def register_chat(self, chat_id, now=None):
        with self._lock, self._conn:
            self._conn.execute("INSERT OR IGNORE INTO chats (chat_id, first_seen) VALUES (?, ?)",
                               (chat_id, now if now is not None else time.time()))

    def chat_ids(self):
        with self._lock:
            return [r["chat_id"] for r in self._conn.execute("SELECT chat_id FROM chats ORDER BY chat_id")]

    def remove_chat(self, chat_id):
        """เลิกส่งข่าว และลบแจ้งเตือนที่ค้างอยู่"""
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM chats WHERE chat_id = ?", (chat_id,))
            self._conn.execute("DELETE FROM alerts WHERE chat_id = ? AND status = 'active'", (chat_id,))

    def keep_chats(self, admin_ids):
        """เหลือผู้รับข่าวเฉพาะแอดมินและผู้ที่ได้รับอนุมัติ"""
        with self._lock, self._conn:
            marks = ",".join("?" * len(admin_ids))
            self._conn.execute(
                f"DELETE FROM chats WHERE chat_id NOT IN ({marks})"
                " AND chat_id NOT IN (SELECT chat_id FROM users WHERE status = 'approved')", tuple(admin_ids))

    def add_access_request(self, chat_id, name, now=None):
        """คืน True เฉพาะคำขอใหม่"""
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT OR IGNORE INTO users (chat_id, name, status, requested_at) VALUES (?, ?, 'pending', ?)",
                (chat_id, name, now if now is not None else time.time()))
            return cur.rowcount > 0

    def get_user(self, chat_id):
        with self._lock:
            row = self._conn.execute("SELECT * FROM users WHERE chat_id = ?", (chat_id,)).fetchone()
        return dict(row) if row else None

    def set_user_status(self, chat_id, status, now=None):
        with self._lock, self._conn:
            self._conn.execute("UPDATE users SET status = ?, decided_at = ? WHERE chat_id = ?",
                               (status, now if now is not None else time.time(), chat_id))

    def list_users(self):
        """รออนุมัติขึ้นก่อน"""
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM users ORDER BY CASE status WHEN 'pending' THEN 0 WHEN 'approved' THEN 1 ELSE 2 END,"
                " requested_at, chat_id").fetchall()
        return [dict(r) for r in rows]

    def add_alert(self, chat_id, level, side, near_dollars, label, created_price,
                  now=None, near_sent=False):
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO alerts (chat_id, level, side, near_dollars, near_sent, label, status,"
                " created_at, created_price) VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?)",
                (chat_id, level, side, near_dollars, 1 if near_sent else 0, label,
                 now if now is not None else time.time(), created_price))
            return cur.lastrowid

    def active_alerts(self):
        with self._lock:
            rows = self._conn.execute("SELECT * FROM alerts WHERE status = 'active' ORDER BY id").fetchall()
        return [_to_alert(r) for r in rows]

    def list_active_alerts(self, chat_id):
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM alerts WHERE status = 'active' AND chat_id = ? ORDER BY id", (chat_id,)).fetchall()
        return [_to_alert(r) for r in rows]

    def count_active_alerts(self, chat_id):
        with self._lock:
            return self._conn.execute(
                "SELECT COUNT(*) FROM alerts WHERE status = 'active' AND chat_id = ?", (chat_id,)).fetchone()[0]

    def chat_ids_with_active_alerts(self):
        with self._lock:
            return [r["chat_id"] for r in self._conn.execute(
                "SELECT DISTINCT chat_id FROM alerts WHERE status = 'active' ORDER BY chat_id")]

    def get_alert(self, alert_id):
        with self._lock:
            row = self._conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
        return _to_alert(row) if row else None

    def delete_alert(self, chat_id, alert_id):
        with self._lock, self._conn:
            cur = self._conn.execute("DELETE FROM alerts WHERE id = ? AND chat_id = ? AND status = 'active'",
                                     (alert_id, chat_id))
            return cur.rowcount > 0

    def mark_near_sent(self, alert_id):
        with self._lock, self._conn:
            self._conn.execute("UPDATE alerts SET near_sent = 1 WHERE id = ?", (alert_id,))

    def mark_fired(self, alert_id, price, now=None):
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE alerts SET status = 'fired', fired_at = ?, fired_price = ? WHERE id = ?",
                (now if now is not None else time.time(), price, alert_id))

    # กันส่งข่าวซ้ำ
    def news_was_sent(self, event_id, kind, chat_id):
        with self._lock:
            return self._conn.execute(
                "SELECT 1 FROM news_sent WHERE event_id = ? AND kind = ? AND chat_id = ?",
                (event_id, kind, chat_id)).fetchone() is not None

    def mark_news_sent(self, event_id, kind, chat_id, now=None):
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR IGNORE INTO news_sent (event_id, kind, chat_id, sent_at) VALUES (?, ?, ?, ?)",
                (event_id, kind, chat_id, now if now is not None else time.time()))

    def count_news_sent(self, since):
        with self._lock:
            return self._conn.execute("SELECT COUNT(*) FROM news_sent WHERE sent_at >= ?", (since,)).fetchone()[0]

    def add_metric(self, name, value, now=None, note=""):
        with self._lock, self._conn:
            self._conn.execute("INSERT INTO metrics (ts, name, value, note) VALUES (?, ?, ?, ?)",
                               (now if now is not None else time.time(), name, float(value), note))

    def metric_summary(self, since):
        with self._lock:
            rows = self._conn.execute(
                "SELECT name, COUNT(*) AS n, SUM(value) AS s, AVG(value) AS a, MAX(value) AS m"
                " FROM metrics WHERE ts >= ? GROUP BY name", (since,)).fetchall()
        return {r["name"]: {"count": r["n"], "sum": r["s"], "avg": r["a"], "max": r["m"]} for r in rows}
