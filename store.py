import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

import psycopg

SESSION_LENGTH = timedelta(hours=8)
MAX_FAILURES = 5
BLOCK_LENGTH = timedelta(minutes=15)

TABLES = """
create table if not exists staff (
    name text primary key,
    salt text not null,
    password_hash text not null,
    role text not null check (role in ('volunteer', 'manager'))
);
create table if not exists decisions (
    id bigint generated always as identity primary key,
    recall_number text not null,
    item text not null,
    decision text not null check (decision in ('discarded', 'kept', 'unsure')),
    decided_by text not null references staff(name),
    decided_at timestamptz not null default now()
);
create table if not exists sessions (
    token_hash text primary key,
    name text not null references staff(name) on delete cascade,
    expires_at timestamptz not null
);
create table if not exists failed_signins (
    id bigint generated always as identity primary key,
    name text not null,
    failed_at timestamptz not null
);
create index if not exists failed_signins_by_name on failed_signins (name, failed_at);
"""


class DatabaseUrlMissing(psycopg.OperationalError):
    """Treated like any other "database is down" problem, so checking keeps working."""


class Blocked(Exception):
    """Too many failed sign-ins for this name."""


def connect():
    address = os.environ.get("DATABASE_URL", "").strip()
    if not address:
        raise DatabaseUrlMissing("DATABASE_URL is not set")
    return psycopg.connect(address, connect_timeout=10)


def now():
    return datetime.now(timezone.utc)


def scramble(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()


def hash_token(token):
    # The token is long and random, so a fast hash is enough. Passwords need scrypt.
    return hashlib.sha256(token.encode()).hexdigest()


# --- Small database steps. The tests replace these with an in-memory version. ---

def lock_name(db, name):
    # Attempts for one name take turns, so many at once cannot slip past the limit.
    db.execute("select pg_advisory_xact_lock(hashtext(%s))", (name,))


def find_staff(db, name):
    return db.execute("select salt, password_hash, role from staff where name = %s", (name,)).fetchone()


def latest_failures(db, name):
    rows = db.execute("""select failed_at from failed_signins where name = %s
                         order by failed_at desc limit %s""", (name, MAX_FAILURES)).fetchall()
    return [when for (when,) in rows]


def add_failure(db, name, when):
    db.execute("delete from failed_signins where failed_at < %s", (when - timedelta(days=1),))
    db.execute("insert into failed_signins (name, failed_at) values (%s, %s)", (name, when))


def clear_failures(db, name):
    db.execute("delete from failed_signins where name = %s", (name,))


def add_session(db, token_hash, name, expires_at):
    db.execute("delete from sessions where expires_at < %s", (now(),))
    db.execute("insert into sessions (token_hash, name, expires_at) values (%s, %s, %s)",
               (token_hash, name, expires_at))


def find_session(db, token_hash):
    return db.execute("""select staff.name, staff.role, sessions.expires_at
                         from sessions join staff on staff.name = sessions.name
                         where sessions.token_hash = %s""", (token_hash,)).fetchone()


def delete_session(db, token_hash):
    db.execute("delete from sessions where token_hash = %s", (token_hash,))


# --- Sign-in rules ---

def is_blocked(failures, at):
    """failures is newest first. The block starts at the 5th failure within 15 minutes."""
    if len(failures) < MAX_FAILURES:
        return False
    newest, oldest = failures[0], failures[MAX_FAILURES - 1]
    return newest - oldest <= BLOCK_LENGTH and at - newest < BLOCK_LENGTH


def sign_in(name, password):
    """Return a new session token, or None if the name or password is wrong."""
    name = name.strip()
    with connect() as db:
        lock_name(db, name)
        if is_blocked(latest_failures(db, name), now()):
            raise Blocked
        # For an unknown name, do the same slow work so the timing gives nothing away.
        salt, saved, role = find_staff(db, name) or ("00" * 16, "", None)
        if not secrets.compare_digest(scramble(password, salt), saved):
            add_failure(db, name, now())
            return None
        clear_failures(db, name)
        token = secrets.token_urlsafe(32)
        add_session(db, hash_token(token), name, now() + SESSION_LENGTH)
        return token


def who_is(token):
    with connect() as db:
        row = find_session(db, hash_token(token))
    if row is None:
        return None
    name, role, expires_at = row
    return {"name": name, "role": role} if expires_at > now() else None


def sign_out(token):
    with connect() as db:
        delete_session(db, hash_token(token))


# --- Decisions ---

def save_decision(recall_number, item, decision, decided_by):
    with connect() as db:
        db.execute("""insert into decisions (recall_number, item, decision, decided_by)
                      values (%s, %s, %s, %s)""", (recall_number, item, decision, decided_by))


def recent_decisions(decision=None):
    with connect() as db:
        return db.execute("""select decided_at, decided_by, item, decision, recall_number
                             from decisions where %s::text is null or decision = %s
                             order by decided_at desc limit 100""", (decision, decision)).fetchall()


# --- Setup, run with: python store.py ---

def create_tables():
    with connect() as db:
        db.execute(TABLES)


def add_staff(name, password, role):
    salt = secrets.token_hex(16)
    with connect() as db:
        db.execute("insert into staff (name, salt, password_hash, role) values (%s, %s, %s, %s)",
                   (name, salt, scramble(password, salt), role))


def main():
    from getpass import getpass
    create_tables()
    print("Tables are ready.")
    name = input("New staff name (or just press Enter to stop): ").strip()
    if not name:
        return
    role = input("Role (volunteer or manager): ").strip().lower()
    if role not in ("volunteer", "manager"):
        raise SystemExit("The role must be volunteer or manager. Nobody was added.")
    password = getpass("Password (at least 12 characters, hidden as you type): ")
    if not 12 <= len(password) <= 200:
        raise SystemExit("The password must be 12 to 200 characters. Nobody was added.")
    add_staff(name, password, role)
    print("Added", name, "as", role)


if __name__ == "__main__":
    try:
        main()
    except DatabaseUrlMissing:
        raise SystemExit("DATABASE_URL is not set in this window. Nothing was changed.")
    except psycopg.errors.UniqueViolation:
        raise SystemExit("That name already exists. Nobody was added.")
    except psycopg.Error as error:
        # Only the type: the full message can contain the database address.
        raise SystemExit(f"Database problem ({type(error).__name__}). Nobody was added.")
