"""Manual fallback for 'forgot password' (the app now emails a reset link when SMTP is set up).
Usage: python reset_password.py someone@example.com
Prints a new one-time password to hand to the person, and logs them out everywhere."""
import secrets
import sys

from accounts import hash_pw, init_db, row, write

if len(sys.argv) != 2:
    sys.exit("Usage: python reset_password.py EMAIL")
init_db()
email = sys.argv[1].strip().lower()
u = row("SELECT id FROM users WHERE email = ?", (email,))
if not u:
    sys.exit(f"No account with email {email}.")
new = secrets.token_urlsafe(9)
write("UPDATE users SET pw = ? WHERE id = ?", (hash_pw(new), u["id"]))
write("DELETE FROM sessions WHERE user_id = ?", (u["id"],))
print(f"New password for {email}: {new}\nAsk them to keep it safe. They can change it in Account settings after logging in.")
