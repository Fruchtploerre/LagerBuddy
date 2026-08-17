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
    """Datenbank initialisieren (Tabellen erstellen + Migration alter Schemata)."""
    conn = get_conn()
    try:
        # Neue Tabellen erstellen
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

            -- Neu-Schema für inventur (ohne Artikel-Spalten mehr)
            CREATE TABLE IF NOT EXISTS inventur (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                datum TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'aktiv'
            );

            -- Neue Scan-Tabelle
            CREATE TABLE IF NOT EXISTS inventur_scan (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                inventur_id INTEGER NOT NULL,
                artikel_id INTEGER NOT NULL,
                notiz TEXT NOT NULL DEFAULT '',
                scanned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (inventur_id) REFERENCES inventur(id),
                FOREIGN KEY (artikel_id) REFERENCES artikel(id)
            );

            -- Einfache Scan-Log-Tabelle (nur Text-Werte, keine Artikel-FK mehr)
            CREATE TABLE IF NOT EXISTS inventur_scan_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                inventur_id INTEGER NOT NULL,
                wert TEXT NOT NULL,
                erfasst_am TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (inventur_id) REFERENCES inventur(id)
            );
        """)
        
        # Migration: Altes inventur-Schema mit (artikel_id, soll, ist, differenz) 
        # prüfen und neu erstellen falls nötig
        try:
            col_check = conn.execute(
                "PRAGMA table_info(inventur)"
            ).fetchall()
            col_names = [c[1] for c in col_check]
            
            if 'artikel_id' in col_names or 'soll' in col_names:
                # Altes Schema vorhanden → umbenennen, neu anlegen, alte Daten verwerfen
                # (alte Inventur-Einträge können nicht direkt migriert werden)
                conn.execute("ALTER TABLE inventur RENAME TO _inventur_old")
                conn.execute("DROP TABLE IF EXISTS inventur_scan")
                conn.executescript("""
                    CREATE TABLE IF NOT EXISTS inventur (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        datum TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'aktiv'
                    );
                    CREATE TABLE IF NOT EXISTS inventur_scan (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        inventur_id INTEGER NOT NULL,
                        artikel_id INTEGER NOT NULL,
                        notiz TEXT NOT NULL DEFAULT '',
                        scanned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (inventur_id) REFERENCES inventur(id),
                        FOREIGN KEY (artikel_id) REFERENCES artikel(id)
                    );
                """)
                print("[init_db] Alte Inventur-Tabelle migriert")
        except Exception as e:
            print(f"[init_db] Schema-Check: {e}")
        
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
