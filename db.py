import sqlite3
from pathlib import Path

DB_PATH = Path("chatbot.db")

def get_conn():
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS learned_answers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        question TEXT UNIQUE NOT NULL,
        answer TEXT NOT NULL
    );
    """)

    conn.commit()
    conn.close()

def register_user(username: str, password: str) -> bool:
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("INSERT INTO users(username, password) VALUES(?, ?)", (username, password))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def login_user(username: str, password: str) -> bool:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM users WHERE username=? AND password=?", (username, password))
    row = cur.fetchone()
    conn.close()
    return row is not None

def find_db_answer(question_norm: str) -> str | None:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT answer FROM learned_answers WHERE question=?", (question_norm,))
    row = cur.fetchone()
    conn.close()
    return row[0] if row else None

def save_db_answer(question_norm: str, answer: str) -> None:
    conn = get_conn()
    cur = conn.cursor()
    # aynı soru varsa güncelle (ödev için pratik)
    cur.execute("""
    INSERT INTO learned_answers(question, answer) VALUES(?, ?)
    ON CONFLICT(question) DO UPDATE SET answer=excluded.answer
    """, (question_norm, answer))
    conn.commit()
    conn.close()
