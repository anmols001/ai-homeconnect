"""Forgot password: one-time links, no account enumeration, and what a reset does to old logins."""
import time

import pytest
from fastapi.testclient import TestClient

import accounts
import resets
from app import app
from test_accounts import signup

NEW = "a-brand-new-pass"


@pytest.fixture
def mails(monkeypatch):
    sent = []
    monkeypatch.setattr(resets, "send_mail", lambda to, subject, body: sent.append((to, body)))
    return sent


def token_in(mail) -> str:
    return mail[1].split("token=")[1].split()[0]


def test_unknown_and_known_emails_get_the_same_answer(mails):
    c = TestClient(app)
    known = signup("rsknown", "tenant")[0].post("/auth/forgot", json={"email": "rsknown@example.com"})
    unknown = c.post("/auth/forgot", json={"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 200 and known.json() == unknown.json()
    assert [m[0] for m in mails] == ["rsknown@example.com"]  # and nothing was sent to the stranger
    assert c.post("/auth/forgot", json={"email": "not an email"}).status_code == 422


def test_reset_changes_the_password_and_logs_everyone_out(mails):
    phone, _ = signup("rsreset", "tenant")
    laptop = TestClient(app)
    assert laptop.post("/auth/login", json={"email": "rsreset@example.com", "password": "secret123"}).status_code == 200
    phone.post("/auth/forgot", json={"email": "RSRESET@example.com"})  # capitals do not matter
    token = token_in(mails[0])
    assert "#/reset?token=" in mails[0][1]

    c = TestClient(app)
    assert c.post("/auth/reset", json={"token": token, "password": "short"}).status_code == 422
    assert c.post("/auth/reset", json={"token": "wrong" + token, "password": NEW}).status_code == 400
    assert c.post("/auth/reset", json={"token": token, "password": NEW}).status_code == 200
    assert phone.get("/auth/me").json() is None and laptop.get("/auth/me").json() is None  # every old login is dead
    assert c.post("/auth/login", json={"email": "rsreset@example.com", "password": "secret123"}).status_code == 401
    assert c.post("/auth/login", json={"email": "rsreset@example.com", "password": NEW}).status_code == 200
    assert c.post("/auth/reset", json={"token": token, "password": "another-pass-1"}).status_code == 400  # one use only


def test_a_reset_kills_older_links_and_expired_links_fail(mails):
    c, user = signup("rsold", "tenant")
    c.post("/auth/forgot", json={"email": "rsold@example.com"})
    c.post("/auth/forgot", json={"email": "rsold@example.com"})
    first, second = (token_in(m) for m in mails)
    assert TestClient(app).post("/auth/reset", json={"token": second, "password": NEW}).status_code == 200
    assert TestClient(app).post("/auth/reset", json={"token": first, "password": NEW}).status_code == 400

    c.post("/auth/forgot", json={"email": "rsold@example.com"})
    accounts.write("UPDATE password_resets SET expires = ? WHERE user_id = ?", (time.time() - 1, user["id"]))
    assert TestClient(app).post("/auth/reset", json={"token": token_in(mails[2]), "password": NEW}).status_code == 400


def test_reset_emails_are_limited_per_hour(mails):
    c, _ = signup("rslimit", "tenant")
    for _ in range(5):
        assert c.post("/auth/forgot", json={"email": "rslimit@example.com"}).status_code == 200
    assert len(mails) == resets.MAX_PER_HOUR


def test_only_a_hash_of_the_token_is_stored(mails):
    c, _ = signup("rshash", "tenant")
    c.post("/auth/forgot", json={"email": "rshash@example.com"})
    token = token_in(mails[0])
    assert not accounts.rows("SELECT 1 FROM password_resets WHERE token_hash = ?", (token,))
    assert accounts.rows("SELECT 1 FROM password_resets WHERE token_hash = ?", (accounts.sha(token),))


def test_send_mail_over_smtp_and_without(monkeypatch, caplog):
    calls = []

    class FakeSMTP:
        def __init__(self, host, port, timeout): calls.append(("connect", host, port))
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self): calls.append("starttls")
        def login(self, user, pw): calls.append(("login", user))
        def send_message(self, msg): calls.append(("send", msg["To"], msg["From"], msg["Subject"]))

    monkeypatch.setattr(resets.smtplib, "SMTP", FakeSMTP)
    for k, v in {"SMTP_HOST": "smtp.example.com", "SMTP_USER": "me@example.com", "SMTP_PASSWORD": "pw"}.items():
        monkeypatch.setenv(k, v)
    resets.send_mail("you@example.com", "Hi", "body")
    assert calls == [("connect", "smtp.example.com", 587), "starttls", ("login", "me@example.com"),
                     ("send", "you@example.com", "me@example.com", "Hi")]

    monkeypatch.setattr(resets.smtplib, "SMTP", lambda *a, **k: (_ for _ in ()).throw(OSError("down")))
    resets.send_mail("you@example.com", "Hi", "body")  # a failing mail server must not raise into the request

    monkeypatch.delenv("SMTP_HOST")
    with caplog.at_level("WARNING", logger="uvicorn.error"):
        resets.send_mail("you@example.com", "Hi", "the link is here")
    assert "No SMTP_HOST" in caplog.text and "the link is here" in caplog.text  # development: the link goes to the log
