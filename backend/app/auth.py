"""Two modes. supabase: the browser signs in with Supabase and sends its token; we check it with Supabase.
local: for trying the app on your own computer only; refuses to start against a remote database."""
import base64, hashlib, hmac, os, secrets, time
from urllib.parse import urlparse
import httpx
from fastapi import Depends, Header, HTTPException
from .db import URL, tx

MODE = os.environ.get("AUTH_MODE", "supabase")
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "")
if MODE == "local" and urlparse(URL).hostname not in ("127.0.0.1", "localhost"):
    raise RuntimeError("AUTH_MODE=local is only allowed with a database on this computer")
if MODE == "supabase" and not (SUPABASE_URL and KEY):
    raise RuntimeError("Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY")
_secret = secrets.token_bytes(32)
_cache: dict = {}
_fails: dict = {}


def hash_password(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + "$" + hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 200_000).hex()


def _sign(body):
    return hmac.new(_secret, body.encode(), "sha256").hexdigest()


def local_login(email, password):
    email = email.lower().strip()
    recent = [t for t in _fails.get(email, []) if t > time.time() - 300]
    if len(recent) >= 8:
        raise HTTPException(429, "Too many attempts. Wait a few minutes.")
    with tx() as c:
        u = c.execute("select * from cbci.app_user where email=%s and active", (email,)).fetchone()
    if not u or not u["password_hash"] or not hmac.compare_digest(
            hash_password(password, u["password_hash"].split("$")[0]), u["password_hash"]):
        _fails[email] = recent + [time.time()]
        raise HTTPException(401, "Wrong email or password")
    body = base64.urlsafe_b64encode(f"{email}|{int(time.time()) + 12 * 3600}".encode()).decode()
    return body + "." + _sign(body)


def _email_from(token):
    if MODE == "local":
        try:
            body, sig = token.split(".")
            if not hmac.compare_digest(sig, _sign(body)):
                raise ValueError
            email, exp = base64.urlsafe_b64decode(body).decode().rsplit("|", 1)
            if int(exp) < time.time():
                raise ValueError
            return email
        except Exception:
            raise HTTPException(401, "Please sign in again")
    hit = _cache.get(token)
    if hit and hit[1] > time.time():
        return hit[0]
    r = httpx.get(f"{SUPABASE_URL}/auth/v1/user", headers={"apikey": KEY, "Authorization": f"Bearer {token}"}, timeout=10)
    if r.status_code != 200:
        raise HTTPException(401, "Please sign in again")
    u = r.json()
    if not u.get("email") or not (u.get("email_confirmed_at") or u.get("confirmed_at")):
        raise HTTPException(401, "Email address is not confirmed")
    if len(_cache) > 500:
        _cache.clear()
    _cache[token] = (u["email"].lower(), time.time() + 60)
    return u["email"].lower()


def user(authorization: str = Header("")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Please sign in")
    email = _email_from(authorization[7:])
    with tx() as c:
        u = c.execute("select email,name,role,can_export,active from cbci.app_user where email=%s", (email,)).fetchone()
    if not u or not u["active"]:
        raise HTTPException(403, "Your account has not been given access. Ask your Admin.")
    return u


def admin(u=Depends(user)):
    if u["role"] != "admin":
        raise HTTPException(403, "Only an Admin can do this")
    return u
