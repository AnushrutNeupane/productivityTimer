import sqlite3
from datetime import datetime


class Logger:
    def __init__(self, path="log.db"):
        self.conn = sqlite3.connect(path, timeout=10)
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                time     TEXT NOT NULL,
                event    TEXT NOT NULL,
                duration INTEGER
            )
            """
        )
        self.conn.commit()

    def logEvent(self, event, duration=None):
        """Insert one row. duration is in whole seconds, or None."""
        self.conn.execute(
            "INSERT INTO events (time, event, duration) VALUES (?, ?, ?)",
            (datetime.now().isoformat(timespec="seconds"), event, duration),
        )
        self.conn.commit()