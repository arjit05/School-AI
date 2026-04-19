"""
Memory database — SQLite store for all episodic memory.

Four tables work together:
  episodes   → raw conversations with timestamps and summaries
  patterns   → extracted facts about the user (preferences, habits, decisions)
  embeddings → vector representations for semantic search
  user_model → the synthesized portrait of who you are
"""

import sqlite3
import json
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "../data/memory.db")


def get_connection():
    """Get a database connection. Creates the file if it doesn't exist."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # lets us access columns by name
    return conn


def initialize():
    """Create all tables on first run. Safe to call multiple times."""
    conn = get_connection()
    c = conn.cursor()

    # Raw conversation storage
    c.execute("""
        CREATE TABLE IF NOT EXISTS episodes (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp   TEXT NOT NULL,
            user_msg    TEXT NOT NULL,
            agent_reply TEXT NOT NULL,
            summary     TEXT,
            topics      TEXT   -- JSON list of topic strings
        )
    """)

    # Extracted facts about the user
    c.execute("""
        CREATE TABLE IF NOT EXISTS patterns (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp  TEXT NOT NULL,
            type       TEXT NOT NULL,  -- preference, habit, decision, goal, emotion
            content    TEXT NOT NULL,
            confidence REAL DEFAULT 0.7,
            source_episode INTEGER  -- which episode this came from
        )
    """)

    # Vector embeddings for semantic search
    # We store them as JSON arrays since SQLite has no native vector type
    c.execute("""
        CREATE TABLE IF NOT EXISTS embeddings (
            episode_id INTEGER PRIMARY KEY,
            vector     TEXT NOT NULL  -- JSON array of floats
        )
    """)

    # The synthesized user model — one JSON document, updated incrementally
    c.execute("""
        CREATE TABLE IF NOT EXISTS user_model (
            id        INTEGER PRIMARY KEY CHECK (id = 1),  -- only one row ever
            updated   TEXT NOT NULL,
            model     TEXT NOT NULL  -- JSON document
        )
    """)

    conn.commit()
    conn.close()
    print("[Memory] Database initialized.")


def save_episode(user_msg: str, agent_reply: str, summary: str = "", topics: list = None) -> int:
    """Store a conversation exchange. Returns the new episode ID."""
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        INSERT INTO episodes (timestamp, user_msg, agent_reply, summary, topics)
        VALUES (?, ?, ?, ?, ?)
    """, (
        datetime.now().isoformat(),
        user_msg,
        agent_reply,
        summary,
        json.dumps(topics or [])
    ))
    episode_id = c.lastrowid
    conn.commit()
    conn.close()
    return episode_id


def save_embedding(episode_id: int, vector: list):
    """Store the embedding vector for an episode."""
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        INSERT OR REPLACE INTO embeddings (episode_id, vector)
        VALUES (?, ?)
    """, (episode_id, json.dumps(vector)))
    conn.commit()
    conn.close()


def save_pattern(type_: str, content: str, confidence: float = 0.7, source_episode: int = None):
    """Store an extracted pattern about the user."""
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        INSERT INTO patterns (timestamp, type, content, confidence, source_episode)
        VALUES (?, ?, ?, ?, ?)
    """, (datetime.now().isoformat(), type_, content, confidence, source_episode))
    conn.commit()
    conn.close()


def get_all_embeddings() -> list[dict]:
    """Fetch all episode embeddings for similarity search."""
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT e.id, e.summary, e.user_msg, em.vector
        FROM episodes e
        JOIN embeddings em ON e.id = em.episode_id
    """)
    rows = c.fetchall()
    conn.close()
    return [{"id": r["id"], "summary": r["summary"],
             "user_msg": r["user_msg"], "vector": json.loads(r["vector"])} for r in rows]


def get_recent_episodes(limit: int = 10) -> list[dict]:
    """Fetch the most recent conversations."""
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT id, timestamp, user_msg, agent_reply, summary, topics
        FROM episodes ORDER BY id DESC LIMIT ?
    """, (limit,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_patterns(type_: str = None, limit: int = 30) -> list[dict]:
    """Fetch learned patterns, optionally filtered by type."""
    conn = get_connection()
    c = conn.cursor()
    if type_:
        c.execute("SELECT * FROM patterns WHERE type=? ORDER BY confidence DESC LIMIT ?",
                  (type_, limit))
    else:
        c.execute("SELECT * FROM patterns ORDER BY confidence DESC LIMIT ?", (limit,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_user_model(model_dict: dict):
    """Overwrite the user model with an updated version."""
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        INSERT OR REPLACE INTO user_model (id, updated, model)
        VALUES (1, ?, ?)
    """, (datetime.now().isoformat(), json.dumps(model_dict)))
    conn.commit()
    conn.close()


def get_user_model() -> dict:
    """Retrieve the current user model, or a blank one if none exists yet."""
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT model FROM user_model WHERE id=1")
    row = c.fetchone()
    conn.close()
    if row:
        return json.loads(row["model"])
    # Default blank model — filled in over time
    return {
        "name": "Pranav",
        "projects": [],
        "preferences": [],
        "thinking_style": [],
        "goals": [],
        "emotional_signals": [],
        "last_updated": ""
    }
