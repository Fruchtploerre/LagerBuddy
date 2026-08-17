"""SQLite-Datenbank für Lager-App."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path
import os

DATA_DIR = Path(os.environ.get("DATA_DIR", "/app/data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "lager.db"

def get_conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db():
    """Datenbank initialisieren (Tabellen erstellen)."""
    conn = get_conn()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS artikel (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                sku TEXT UNIQUE NOT NULL,
                menge INTEGER NOT NULL DEFAULT 0,
                mindestbestand INTEGER NOT NULL DEFAULT 0,
                lagerort TEXT NOT NULL DEFAULT '',
                preis REAL NOT NULL DEFAULT 0.0,
                notiz TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS inventur (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                datum TEXT NOT NULL,
                artikel_id INTEGER NOT NULL,
                soll INTEGER NOT NULL,
                ist INTEGER NOT NULL,
                differenz INTEGER NOT NULL,
                FOREIGN KEY (artikel_id) REFERENCES artikel(id)
            );
        """)
        conn.commit()
    finally:
        conn.close()

@contextmanager
def db_session():
    conn = get_conn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
