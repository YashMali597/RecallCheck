"""Tests for sign-in, roles and decisions.

An in-memory store stands in for Postgres, so these run anywhere. They test the
rules in app.py and store.py, but NOT the SQL itself.
"""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import psycopg
import pytest
from fastapi.testclient import TestClient

import store
from app import app

PASSWORD = "correct horse battery"


class FakeStore:
    def __init__(self):
        self.time = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.staff, self.failures, self.sessions, self.decisions = {}, [], {}, []
        for name, role in [("Vera", "volunteer"), ("Mina", "manager")]:
            salt = "ab" * 16
            self.staff[name] = (salt, store.scramble(PASSWORD, salt), role)

    @contextmanager
    def connect(self):
        yield None

    def now(self):
        return self.time

    def lock_name(self, db, name):
        pass

    def find_staff(self, db, name):
        return self.staff.get(name)

    def latest_failures(self, db, name):
        return sorted((when for who, when in self.failures if who == name), reverse=True)[:store.MAX_FAILURES]

    def add_failure(self, db, name, when):
        self.failures.append((name, when))

    def clear_failures(self, db, name):
        self.failures = [row for row in self.failures if row[0] != name]

    def add_session(self, db, token_hash, name, expires_at):
        self.sessions[token_hash] = (name, expires_at)

    def find_session(self, db, token_hash):
        if token_hash not in self.sessions:
            return None
        name, expires_at = self.sessions[token_hash]
        return name, self.staff[name][2], expires_at

    def delete_session(self, db, token_hash):
        self.sessions.pop(token_hash, None)

    def save_decision(self, recall_number, item, decision, decided_by):
        self.decisions.append((self.time, decided_by, item, decision, recall_number))

    def recent_decisions(self, decision=None):
        return [row for row in reversed(self.decisions) if decision in (None, row[3])]

    def install(self, monkeypatch):
        for name in ("connect", "now", "lock_name", "find_staff", "latest_failures", "add_failure",
                     "clear_failures", "add_session", "find_session", "delete_session",
                     "save_decision", "recent_decisions"):
            monkeypatch.setattr(store, name, getattr(self, name))


@pytest.fixture(autouse=True)
def no_real_database(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)


@pytest.fixture
def fake(monkeypatch):
    fake = FakeStore()
    fake.install(monkeypatch)
    return fake


@pytest.fixture
def client():
    return TestClient(app, base_url="http://localhost")


def sign_in(client, name="Vera", password=PASSWORD):
    return client.post("/signin", json={"name": name, "password": password})


def save(client):
    return client.post("/decisions", json={"recall_number": "F-1", "item": "Mints", "decision": "kept"})


# --- Signing in and out ---

def test_wrong_password_and_wrong_name_look_the_same(fake, client):
    wrong_password = sign_in(client, password="nope")
    wrong_name = sign_in(client, name="Nobody")
    assert wrong_password.status_code == wrong_name.status_code == 401
    assert wrong_password.json() == wrong_name.json()
    assert "set-cookie" not in wrong_password.headers
    assert client.get("/me").status_code == 401


def test_sign_in(fake, client):
    assert sign_in(client, name=" Vera ").status_code == 200
    assert client.get("/me").json() == {"name": "Vera", "role": "volunteer"}


def test_only_a_hash_of_the_token_is_stored(fake, client):
    sign_in(client)
    token = client.cookies["session"]
    assert list(fake.sessions) == [store.hash_token(token)]
    assert token not in fake.sessions


def test_cookie_rules(fake, client):
    local = sign_in(client).headers["set-cookie"].lower()
    assert "httponly" in local and "samesite=lax" in local and "max-age=28800" in local
    assert "secure" not in local
    online = TestClient(app, base_url="https://pantry.example")
    assert "secure" in sign_in(online).headers["set-cookie"].lower()


def test_sign_out_ends_the_session_on_the_server(fake, client):
    sign_in(client)
    token = client.cookies["session"]
    assert client.post("/signout").status_code == 200
    assert "session" not in client.cookies
    assert fake.sessions == {}
    client.cookies.set("session", token)  # a stolen copy of the cookie
    assert client.get("/me").status_code == 401


def test_session_expires_after_8_hours(fake, client):
    sign_in(client)
    fake.time += timedelta(hours=7, minutes=59)
    assert client.get("/me").status_code == 200
    fake.time += timedelta(minutes=1)
    assert client.get("/me").status_code == 401
    assert save(client).status_code == 401
    assert fake.decisions == []


# --- The failed sign-in limit ---

@pytest.mark.parametrize("name", ["Vera", "Nobody"])
def test_five_failures_block_the_name_for_15_minutes(fake, client, name):
    # Spread out, so the block must run from the 5th failure and not the first.
    for _ in range(5):
        assert sign_in(client, name, "nope").status_code == 401
        fake.time += timedelta(minutes=3)
    fake.time += timedelta(minutes=11)  # 14 minutes after the 5th failure
    assert sign_in(client, name).status_code == 429
    fake.time += timedelta(minutes=1)
    assert sign_in(client, name).status_code == (200 if name == "Vera" else 401)


def test_block_is_only_for_that_name(fake, client):
    for _ in range(5):
        sign_in(client, "Vera", "nope")
    assert sign_in(client, "Mina").status_code == 200


def test_slow_failures_do_not_block(fake, client):
    for _ in range(6):
        assert sign_in(client, password="nope").status_code == 401
        fake.time += timedelta(minutes=4)
    assert sign_in(client).status_code == 200


def test_signing_in_clears_old_failures(fake, client):
    for _ in range(4):
        sign_in(client, password="nope")
    assert sign_in(client).status_code == 200
    assert sign_in(client, password="nope").status_code == 401
    assert sign_in(client).status_code == 200


# --- Roles and decisions ---

@pytest.mark.parametrize("path", ["/report", "/report-page"])
def test_report_is_for_managers_only(fake, client, path):
    assert client.get(path).status_code == 401
    sign_in(client, "Vera")
    assert client.get(path).status_code == 403
    sign_in(client, "Mina")
    assert client.get(path).status_code == 200


def test_decisions_need_sign_in_and_can_be_filtered(fake, client):
    assert save(client).status_code == 401
    sign_in(client, "Mina")
    assert save(client).json() == {"saved": True, "by": "Mina"}
    assert [row["item"] for row in client.get("/report?decision=kept").json()] == ["Mints"]
    assert client.get("/report?decision=discarded").json() == []
    assert client.get("/report?decision=eaten").status_code == 422


# --- No database ---

def test_checking_works_with_no_database(client):
    client.cookies.set("session", "left over from before")
    for path in ("/", "/signin", "/health", "/style.css", "/common.js"):
        assert client.get(path).status_code == 200
    answer = client.get("/check", params={"barcode": "850008160790"})
    assert answer.status_code == 200
    assert answer.json()["result"] in ("BARCODE MATCH", "NO MATCH FOUND")


def test_staff_features_say_unavailable_with_no_database(client):
    assert sign_in(client).status_code == 503
    client.cookies.set("session", "left over from before")
    for response in (client.get("/me"), client.get("/report-page"), save(client)):
        assert response.status_code == 503
        assert "unavailable" in response.text


def test_missing_tables_say_unavailable(client, monkeypatch):
    def broken():
        raise psycopg.errors.UndefinedTable("no such table")
    monkeypatch.setattr(store, "connect", broken)
    assert sign_in(client).status_code == 503


def test_sign_out_with_no_database_still_forgets_the_cookie(client):
    client.cookies.set("session", "abc", domain="localhost.local", path="/")
    response = client.post("/signout")
    assert response.status_code == 503
    assert "max-age=0" in response.headers["set-cookie"].lower()
