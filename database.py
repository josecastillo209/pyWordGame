import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "player_data.db")

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS players (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS solved_puzzles (
                id INTEGER PRIMARY KEY,
                player_id INTEGER NOT NULL,
                difficulty TEXT NOT NULL,
                total_score INTEGER NOT NULL,
                guesses INTEGER NOT NULL,
                time_seconds INTEGER NOT NULL,
                solved_at TEXT NOT NULL,
                FOREIGN KEY (player_id) REFERENCES players(id)
            )
        """)
        conn.commit()

def get_or_create_player(name="Player"):
    init_db()
    with get_connection() as conn:
        row = conn.execute("SELECT id, name FROM players LIMIT 1").fetchone()
        if row:
            return row["id"], row["name"]
        now = datetime.now().isoformat(timespec="seconds")
        cur = conn.execute(
            "INSERT INTO players (name, created_at) VALUES (?, ?)",
            (name, now)
        )
        conn.commit()
        return cur.lastrowid, name

def update_player_name(player_id, new_name):
    with get_connection() as conn:
        conn.execute("UPDATE players SET name = ? WHERE id = ?", (new_name, player_id))
        conn.commit()

def record_solved_puzzle(player_id, difficulty, total_score, guesses, time_seconds):
    with get_connection() as conn:
        now = datetime.now().isoformat(timespec="seconds")
        conn.execute("""
            INSERT INTO solved_puzzles
            (player_id, difficulty, total_score, guesses, time_seconds, solved_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (player_id, difficulty, total_score, guesses, time_seconds, now))
        conn.commit()

def get_player_stats(player_id):
    with get_connection() as conn:
        total = conn.execute(
            "SELECT COUNT(*) as c FROM solved_puzzles WHERE player_id = ?",
            (player_id,)
        ).fetchone()["c"]

        by_diff = conn.execute("""
            SELECT difficulty, COUNT(*) as c
            FROM solved_puzzles
            WHERE player_id = ?
            GROUP BY difficulty
        """, (player_id,)).fetchall()

        history = conn.execute("""
            SELECT difficulty, total_score, guesses, time_seconds, solved_at
            FROM solved_puzzles
            WHERE player_id = ?
            ORDER BY solved_at DESC
            LIMIT 50
        """, (player_id,)).fetchall()

        return {
            "total": total,
            "by_difficulty": {row["difficulty"]: row["c"] for row in by_diff},
            "history": [dict(row) for row in history]
        }