import os
import sqlite3
from contextlib import contextmanager

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "civic_clean.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def get_db():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Initializes tables matching the required schema and handles migrations."""
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Table: users
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'citizen',
                reputation_score INTEGER NOT NULL DEFAULT 0
            );
        """)

        # Table: reports
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                photo_path TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                description TEXT,
                severity TEXT,
                is_verified INTEGER,
                confidence REAL,
                cluster_id INTEGER,
                status TEXT NOT NULL DEFAULT 'Pending',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                after_photo_path TEXT,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );
        """)

        # Table: campaigns (empty for now, for future campaign scheduler module)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS campaigns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                location TEXT NOT NULL,
                scheduled_date TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Scheduled'
            );
        """)

        # Migration: Ensure cleanup verification columns exist
        cursor.execute("PRAGMA table_info(reports);")
        columns = [row["name"] if isinstance(row, sqlite3.Row) else row[1] for row in cursor.fetchall()]

        if "cleanup_verified" not in columns:
            cursor.execute("ALTER TABLE reports ADD COLUMN cleanup_verified INTEGER DEFAULT 0;")
        if "cleanup_verified_at" not in columns:
            cursor.execute("ALTER TABLE reports ADD COLUMN cleanup_verified_at TEXT;")
        if "confidence" not in columns:
            cursor.execute("ALTER TABLE reports ADD COLUMN confidence REAL;")
        if "is_synthetic" not in columns:
            cursor.execute("ALTER TABLE reports ADD COLUMN is_synthetic INTEGER DEFAULT 0;")
        
        # Module 4: Fraud & Duplicate Detection columns
        if "image_sha256" not in columns:
            cursor.execute("ALTER TABLE reports ADD COLUMN image_sha256 TEXT;")
        if "image_dhash" not in columns:
            cursor.execute("ALTER TABLE reports ADD COLUMN image_dhash TEXT;")
        if "fraud_score" not in columns:
            cursor.execute("ALTER TABLE reports ADD COLUMN fraud_score INTEGER DEFAULT 0;")
        if "fraud_decision" not in columns:
            cursor.execute("ALTER TABLE reports ADD COLUMN fraud_decision TEXT DEFAULT 'ACCEPT';")
        if "merged_into_report_id" not in columns:
            cursor.execute("ALTER TABLE reports ADD COLUMN merged_into_report_id INTEGER;")
        if "reporter_count" not in columns:
            cursor.execute("ALTER TABLE reports ADD COLUMN reporter_count INTEGER DEFAULT 1;")
        if "fraud_flags" not in columns:
            cursor.execute("ALTER TABLE reports ADD COLUMN fraud_flags TEXT;")
