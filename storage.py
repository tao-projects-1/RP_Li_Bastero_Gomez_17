"""SQLite storage for players and results.

Only the standard library is used (``sqlite3``), so nothing extra has to be
installed.  The database file lives in ``~/.ros/ddr_bomb.sqlite3`` by default
and can be changed with the ``~db_path`` parameter or the ``DDR_DB``
environment variable.

Called by:
  * ``info_user_node``  -> inserts/looks up the player profiles
  * ``result_node``     -> stores every finished game
  * ``run_game.py``     -> refreshes the schema at start, wipes it on exit
"""

import os
import sqlite3
import threading
import time

DEFAULT_PATH = os.path.join(os.path.expanduser("~"), ".ros", "ddr_bomb.sqlite3")

SCHEMA = """
CREATE TABLE IF NOT EXISTS players (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL,
    username   TEXT    NOT NULL UNIQUE,
    age        INTEGER NOT NULL,
    created_at TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS results (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id INTEGER,
    username  TEXT    NOT NULL,
    score     INTEGER NOT NULL,
    level     INTEGER,
    max_combo INTEGER,
    reason    TEXT,
    played_at TEXT    NOT NULL,
    FOREIGN KEY (player_id) REFERENCES players (id)
);
"""


class Storage:
    """Thin, dependency-free wrapper around the SQLite file."""

    def __init__(self, path=None):
        self.path = path or os.environ.get("DDR_DB") or DEFAULT_PATH
        directory = os.path.dirname(os.path.abspath(self.path))
        if directory:
            os.makedirs(directory, exist_ok=True)
        # rospy runs the service callbacks in another thread
        self.connection = sqlite3.connect(self.path, timeout=5.0,
                                          check_same_thread=False)
        self._lock = threading.Lock()
        self.connection.row_factory = sqlite3.Row
        self.refresh()

    # ------------------------------------------------------------------ schema
    def refresh(self):
        """Create the schema when missing and return ``(players, results)``."""
        with self._lock:
            with self.connection:
                self.connection.executescript(SCHEMA)
        return self.counts()

    def counts(self):
        with self._lock:
            players = self.connection.execute("SELECT COUNT(*) FROM players").fetchone()[0]
            results = self.connection.execute("SELECT COUNT(*) FROM results").fetchone()[0]
        return int(players), int(results)

    # ----------------------------------------------------------------- players
    def list_players(self):
        with self._lock:
            rows = self.connection.execute(
                "SELECT id, name, username, age FROM players ORDER BY id DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def get_player(self, player_id):
        with self._lock:
            row = self.connection.execute(
                "SELECT id, name, username, age FROM players WHERE id = ?", (player_id,)
            ).fetchone()
        return dict(row) if row else None

    def find_player(self, username):
        with self._lock:
            row = self.connection.execute(
                "SELECT id, name, username, age FROM players WHERE username = ?",
                (username,),
            ).fetchone()
        return dict(row) if row else None

    def add_player(self, name, username, age):
        """Insert a player; if the username exists, update it and reuse the row."""
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        # everything inside the lock must not call another locked method
        with self._lock, self.connection:
            row = self.connection.execute(
                "SELECT id FROM players WHERE username = ?", (username,)
            ).fetchone()
            if row:
                player_id = row["id"]
                self.connection.execute(
                    "UPDATE players SET name = ?, age = ? WHERE id = ?",
                    (name, int(age), player_id),
                )
            else:
                cursor = self.connection.execute(
                    "INSERT INTO players (name, username, age, created_at) "
                    "VALUES (?, ?, ?, ?)", (name, username, int(age), now),
                )
                player_id = cursor.lastrowid
        return self.get_player(player_id)

    # ----------------------------------------------------------------- results
    def add_result(self, username, score, level=0, max_combo=0, reason=""):
        player = self.find_player(username)
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        with self._lock, self.connection:
            cursor = self.connection.execute(
                "INSERT INTO results (player_id, username, score, level, max_combo, "
                "reason, played_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (player["id"] if player else None, username, int(score),
                 int(level), int(max_combo), reason or "", now),
            )
        return cursor.lastrowid

    def best_score(self, username):
        with self._lock:
            row = self.connection.execute(
                "SELECT MAX(score) FROM results WHERE username = ?", (username,)
            ).fetchone()
        return int(row[0]) if row and row[0] is not None else 0

    def count_results(self, username):
        with self._lock:
            row = self.connection.execute(
                "SELECT COUNT(*) FROM results WHERE username = ?", (username,)
            ).fetchone()
        return int(row[0]) if row else 0

    def total_score(self, username):
        """Sum of every score of the player (total points)."""
        with self._lock:
            row = self.connection.execute(
                "SELECT COALESCE(SUM(score), 0) FROM results WHERE username = ?",
                (username,),
            ).fetchone()
        return int(row[0]) if row else 0

    def ranking(self, limit=5):
        """Players ordered by best single-game score (then by total score)."""
        with self._lock:
            rows = self.connection.execute(
                "SELECT username, MAX(score) AS best, SUM(score) AS total, "
                "       COUNT(*) AS games FROM results GROUP BY username "
                "ORDER BY best DESC, total DESC, username ASC LIMIT ?",
                (int(limit),),
            ).fetchall()
        return [dict(row) for row in rows]

    def rank_of(self, username):
        """1-based rank of the player by best single-game score and player count."""
        with self._lock:
            best = self.connection.execute(
                "SELECT COALESCE(MAX(score), 0) FROM results WHERE username = ?",
                (username,),
            ).fetchone()[0]
            higher = self.connection.execute(
                "SELECT COUNT(*) FROM (SELECT username, MAX(score) AS best "
                "FROM results GROUP BY username HAVING best > ?)", (best,),
            ).fetchone()[0]
            players = self.connection.execute(
                "SELECT COUNT(DISTINCT username) FROM results"
            ).fetchone()[0]
        return int(higher) + 1, int(players)

    def history(self, username, limit=5):
        with self._lock:
            rows = self.connection.execute(
                "SELECT score, played_at FROM results WHERE username = ? "
                "ORDER BY id DESC LIMIT ?", (username, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    # -------------------------------------------------------------------- misc
    def wipe(self):
        """Delete every row (called when the player exits on purpose)."""
        with self._lock:
            with self.connection:
                self.connection.execute("DELETE FROM results")
                self.connection.execute("DELETE FROM players")
                self.connection.execute("DELETE FROM sqlite_sequence")
            self.connection.execute("VACUUM")
        return self.counts()

    def close(self):
        with self._lock:
            try:
                self.connection.close()
            except sqlite3.Error:
                pass
