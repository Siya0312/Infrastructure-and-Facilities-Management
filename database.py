import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from hashlib import pbkdf2_hmac
from secrets import token_urlsafe, token_bytes

DB = os.getenv("IFM_DB", "campus.db")


@contextmanager
def transaction():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
    finally:
        conn.close()


def digest(password, salt):
    return pbkdf2_hmac("sha256", password.encode(), salt, 600000)


def setup():
    with transaction() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          name TEXT PRIMARY KEY, role TEXT, salt BLOB, hash BLOB, active INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS sessions(
          token TEXT PRIMARY KEY, name TEXT REFERENCES users, expires INTEGER);
        CREATE TABLE IF NOT EXISTS rooms(
          id INTEGER PRIMARY KEY, code TEXT UNIQUE COLLATE NOCASE, name TEXT, building TEXT,
          kind TEXT, location TEXT, capacity INTEGER CHECK(capacity>0), status TEXT);
        CREATE TABLE IF NOT EXISTS assets(
          id INTEGER PRIMARY KEY, tag TEXT UNIQUE COLLATE NOCASE, category TEXT, description TEXT,
          serial TEXT, room INTEGER REFERENCES rooms, purchased TEXT, warranty TEXT, condition TEXT);
        CREATE TABLE IF NOT EXISTS tickets(
          id INTEGER PRIMARY KEY, owner TEXT REFERENCES users, room INTEGER REFERENCES rooms,
          asset INTEGER REFERENCES assets, category TEXT, priority TEXT, description TEXT,
          status TEXT DEFAULT 'Submitted', technician TEXT REFERENCES users, due TEXT,
          note TEXT DEFAULT '', created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS reviews(
          ticket INTEGER PRIMARY KEY REFERENCES tickets(id) ON DELETE CASCADE,
          reviewer TEXT NOT NULL REFERENCES users(name),
          decision TEXT NOT NULL CHECK(decision IN ('Accepted','Rejected')),
          priority TEXT NOT NULL, reason TEXT NOT NULL,
          created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS work_orders(
          id INTEGER PRIMARY KEY,
          ticket INTEGER NOT NULL UNIQUE REFERENCES tickets(id) ON DELETE CASCADE,
          technician TEXT NOT NULL REFERENCES users(name), due TEXT NOT NULL,
          instructions TEXT NOT NULL,
          status TEXT NOT NULL CHECK(status IN ('Assigned','In progress','Blocked','Resolved','Closed')));
        CREATE TABLE IF NOT EXISTS task_events(
          id INTEGER PRIMARY KEY, ticket INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
          actor TEXT NOT NULL REFERENCES users(name), created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          action TEXT NOT NULL, old_status TEXT, new_status TEXT NOT NULL, note TEXT NOT NULL,
          materials TEXT, technician TEXT REFERENCES users(name), due TEXT);
        CREATE TABLE IF NOT EXISTS history(
          id INTEGER PRIMARY KEY, actor TEXT, entity TEXT, ref INTEGER, detail TEXT,
          created TEXT DEFAULT CURRENT_TIMESTAMP);
        """)
        # Older versions kept only the latest note. Recover instructions only
        # when that note still represents the original assignment.
        db.execute("""INSERT INTO work_orders(ticket,technician,due,instructions,status)
                      SELECT id,technician,due,
                             CASE WHEN status='Assigned' THEN COALESCE(note,'') ELSE '' END,
                             status
                      FROM tickets WHERE technician IS NOT NULL AND due IS NOT NULL
                      AND status IN ('Assigned','In progress','Blocked','Resolved','Closed')
                      ON CONFLICT(ticket) DO NOTHING""")
        if db.execute("SELECT count(*) FROM users").fetchone()[0]:
            return
        accounts = []
        for name in ['admin','student','staff','supervisor','tech','tech2']:
            salt, password = token_bytes(16), token_urlsafe(12)
            role = 'tech' if name == 'tech2' else name
            db.execute("INSERT INTO users VALUES(?,?,?,?,1)",
                       (name, role, salt, digest(password,salt)))
            accounts.append(f"{name}  {password}")
        db.execute("INSERT INTO rooms VALUES(1,'CS-201','Networks Lab','Computer Engineering','Lab','Floor 2',40,'Active')")
        db.execute("INSERT INTO assets VALUES(1,'PR-01','Projector','Ceiling projector','P203',1,'2025-01-01','2028-01-01','Working')")
        path = Path(DB).parent / 'accounts.txt'
        path.write_text('\n'.join(accounts))
        path.chmod(0o600)
        print('Local demo passwords written to', path)


if __name__ == '__main__':
    setup()
