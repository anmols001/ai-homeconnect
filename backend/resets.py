"""Forgot password: email a one-time link that lets the person choose a new password.

Mail goes out over SMTP when SMTP_HOST is set (see README). Without it the link is printed in the server log, which is
enough for development and demos. The response to /auth/forgot is the same whether or not the email has an account."""
import logging
import os
import secrets
import smtplib
import time
from contextlib import closing
from email.message import EmailMessage

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field

from accounts import EMAIL, _con, hash_pw, row, sha, write, write_many

log = logging.getLogger("uvicorn.error")
LINK_MINUTES = 30
MAX_PER_HOUR = 3  # reset emails per account, so nobody can use us to flood someone's inbox
SCHEMA = """
CREATE TABLE IF NOT EXISTS password_resets (
  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), expires REAL NOT NULL, created REAL NOT NULL);
"""
router = APIRouter()


def init_resets():
    with closing(_con()) as con:
        con.executescript(SCHEMA)


def send_mail(to: str, subject: str, body: str):
    host = os.environ.get("SMTP_HOST")
    if not host:
        log.warning("No SMTP_HOST set, so no email was sent. %s -> %s\n%s", subject, to, body)
        return
    msg = EmailMessage()
    msg["To"], msg["Subject"] = to, subject
    msg["From"] = os.environ.get("SMTP_FROM") or os.environ.get("SMTP_USER", "")
    msg.set_content(body)
    try:
        with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", "587")), timeout=15) as s:
            s.starttls()
            if os.environ.get("SMTP_USER"):
                s.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
            s.send_message(msg)
    except Exception:  # the person is told "if there is an account we emailed it" either way, so only the log can show a failure
        log.exception("Could not send email to %s", to)


class Forgot(BaseModel):
    email: str = Field(pattern=EMAIL, max_length=120)


@router.post("/auth/forgot")
def forgot(body: Forgot, background: BackgroundTasks):
    u = row("SELECT id, email FROM users WHERE email = ?", (body.email.strip().lower(),))
    recent = u and row("SELECT COUNT(*) AS n FROM password_resets WHERE user_id = ? AND created > ?", (u["id"], time.time() - 3600))["n"]
    if u and recent < MAX_PER_HOUR:
        token = secrets.token_urlsafe(32)
        write("INSERT INTO password_resets VALUES (?, ?, ?, ?)", (sha(token), u["id"], time.time() + LINK_MINUTES * 60, time.time()))
        site = os.environ.get("SITE_URL", "http://localhost:5173").rstrip("/")
        background.add_task(  # sent after the reply, so an existing account does not answer more slowly than a missing one
            send_mail, u["email"], "Reset your AI HomeConnect password",
            f"Someone asked to reset the password for this account.\n\nChoose a new one here (the link works once, for {LINK_MINUTES} minutes):\n"
            f"{site}/#/reset?token={token}\n\nIf it was not you, ignore this email. Your password stays as it is.")
    return {"ok": True}


class Reset(BaseModel):
    token: str = Field(max_length=100)
    password: str = Field(min_length=8, max_length=128)


@router.post("/auth/reset")
def reset(body: Reset):
    r = row("SELECT user_id FROM password_resets WHERE token_hash = ? AND expires > ?", (sha(body.token), time.time()))
    if not r:
        raise HTTPException(400, "This link has expired or was already used. Ask for a new one.")
    write_many([  # all three or none: a crash in between must not leave the link usable or the old logins alive
        ("UPDATE users SET pw = ? WHERE id = ?", (hash_pw(body.password), r["user_id"])),
        ("DELETE FROM password_resets WHERE user_id = ?", (r["user_id"],)),  # one use only, and any older links die too
        ("DELETE FROM sessions WHERE user_id = ?", (r["user_id"],)),  # logs out every device, in case the account was not safe
    ])
    return {"ok": True}
