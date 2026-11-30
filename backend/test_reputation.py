import sys
import os
import sqlite3

# Current path fix for backend imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from services.reputation_service import compute_score, _tier, recompute_user

def setup_test_db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            name TEXT,
            role TEXT,
            reputation_score INTEGER DEFAULT 60
        );
    """)
    conn.execute("""
        CREATE TABLE reports (
            id INTEGER PRIMARY KEY,
            user_id INTEGER,
            is_verified INTEGER,
            status TEXT,
            fraud_decision TEXT
        );
    """)
    conn.execute("INSERT INTO users (id, name, role) VALUES (1, 'Test User', 'citizen');")
    return conn

if __name__ == "__main__":
    conn = setup_test_db()
    conn.execute("INSERT INTO reports (user_id, is_verified, status, fraud_decision) VALUES (1, 1, 'Cleaned', 'ACCEPT');")
    res = recompute_user(conn, 1)
    print("----------------------------------------")
    print("TEST SUCCESSFUL! Calculated Result:", res)
    print("----------------------------------------")