"""Set a password for local mode only.  python set_password.py you@yourfirm.com"""
import getpass, sys
from app import auth
from app.db import tx

if auth.MODE != "local":
    sys.exit("Only for AUTH_MODE=local. With Supabase, set passwords in Supabase.")
pw = getpass.getpass("New password (8+ characters): ")
if len(pw) < 8 or pw != getpass.getpass("Again: "):
    sys.exit("Too short, or the two did not match.")
with tx() as c:
    n = c.execute("update cbci.app_user set password_hash=%s where email=%s",
                  (auth.hash_password(pw), sys.argv[1].lower())).rowcount
print("Password set." if n else "No such user. Load with --admin first.")
