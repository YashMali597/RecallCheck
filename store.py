import hashlib
import os
import secrets

import psycopg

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
"""


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=10)


def scramble(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()


def add_staff(name, password, role):
    salt = secrets.token_hex(16)
    with connect() as db:
        db.execute(TABLES)
        db.execute("insert into staff (name, salt, password_hash, role) values (%s, %s, %s, %s)",
                   (name, salt, scramble(password, salt), role))


def find_role(name, password):
    with connect() as db:
        row = db.execute("select salt, password_hash, role from staff where name = %s", (name,)).fetchone()
    salt, saved, role = row or ("00" * 16, "", None)
    correct = secrets.compare_digest(scramble(password, salt), saved)
    return role if correct else None


def save_decision(recall_number, item, decision, decided_by):
    with connect() as db:
        db.execute("""insert into decisions (recall_number, item, decision, decided_by)
                      values (%s, %s, %s, %s)""", (recall_number, item, decision, decided_by))


def recent_decisions():
    with connect() as db:
        return db.execute("""select decided_at, decided_by, item, decision, recall_number
                             from decisions order by decided_at desc limit 100""").fetchall()


if __name__ == "__main__":
    from getpass import getpass
    name = input("Name: ").strip()
    role = input("Role (volunteer or manager): ").strip()
    password = getpass("Password (at least 12 characters, hidden as you type): ")
    if len(password) < 12:
        raise SystemExit("Too short. Nothing was saved.")
    add_staff(name, password, role)
    print("Added", name, "as", role)