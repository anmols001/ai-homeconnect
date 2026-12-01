"""Give an existing account admin rights. Usage: python make_admin.py someone@example.com
Admins are made here on purpose, never through the website, so nobody can sign themselves up as one."""
import sys

from accounts import init_db, row, write

if len(sys.argv) != 2:
    sys.exit("Usage: python make_admin.py EMAIL")
init_db()
email = sys.argv[1].strip().lower()
if not row("SELECT 1 FROM users WHERE email = ?", (email,)):
    sys.exit(f"No account with email {email}. Sign up on the website first.")
write("UPDATE users SET is_admin = 1 WHERE email = ?", (email,))
print(f"{email} is now an admin. Log out and back in to see the Admin page.")
