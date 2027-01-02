"""Who can sign in, managed inside the app: add, give a new password, delete. With Supabase this needs the secret key, which never leaves the server."""
import re, secrets, time
import httpx
from fastapi import HTTPException
from . import auth
from .db import read, tx

HOURS = 24
# easy to say on the phone: short, known to everyone, and no two sound alike
WORDS = """apple arrow bamboo banana basket beach bell bird boat book bottle bridge bucket butter button camel candle carpet castle chair cherry circle clock cloud
coconut coffee copper cotton cricket crown curtain desert diamond dolphin donkey dragon drum eagle engine falcon farmer feather finger flag flower forest garden ginger
guitar hammer harbour helmet honey island jacket jasmine jungle kettle kite ladder lemon leopard lion lotus mango marble market mirror monkey mountain needle
ocean onion orange paddle palace paper parrot peacock pencil pepper piano pillow planet pocket potato pumpkin puzzle rabbit radio rainbow ribbon river rocket saddle
sandal school shadow silver sparrow spoon squirrel station summer sunset table teak temple thunder tiger tomato tower train tunnel turtle umbrella valley velvet
village violin walnut water whistle window winter yellow zebra""".split()
_web = httpx.Client(timeout=12)


def bad(msg, code=400):
    raise HTTPException(code, msg)


def made_up():
    return f"{secrets.choice(WORDS)}-{secrets.choice(WORDS)}-{secrets.randbelow(9000) + 1000}-{secrets.choice(WORDS)}"


def _supabase(method, path, body=None):
    key, url = auth.SECRET, auth.SUPABASE_URL + "/auth/v1/admin/users" + path
    both = {"apikey": key, "Authorization": "Bearer " + key}
    try:
        # the new keys go in one header only; the older ones, which start with eyJ, in both
        r = _web.request(method, url, json=body, headers=both if key.startswith("eyJ") else {"apikey": key})
        if r.status_code in (401, 403) and not key.startswith("eyJ"):
            r = _web.request(method, url, json=body, headers=both)
    except httpx.HTTPError:
        bad("The sign-in service did not answer. Nothing was changed. Try again in a minute.", 502)
    if r.status_code in (401, 403):
        print("Supabase refused the secret key:", r.status_code, flush=True)
        bad("Supabase did not accept the secret key. Check SUPABASE_SECRET_KEY in Railway.", 502)
    return r


def _find(email):
    for n in range(1, 26):
        r = _supabase("GET", f"?page={n}&per_page=200")
        if r.status_code != 200:
            bad("The sign-in service could not list its people. Nothing was changed.", 502)
        x = r.json()
        x = x.get("users", []) if isinstance(x, dict) else x
        for u in x:
            if (u.get("email") or "").lower() == email:
                return u["id"]
        if len(x) < 200:
            return None


def _set_login(c, email, word):
    """Gives this person's login the password, making the login if there is none. Returns the password that was accepted."""
    if auth.MODE == "local":
        c.execute("update cbci.app_user set password_hash=%s where email=%s", (auth.hash_password(word), email))
        return word
    uid = _find(email)
    for w in (word, word.capitalize()):   # the second try is for a project that insists on a capital letter
        r = _supabase("PUT", "/" + uid, {"password": w, "email_confirm": True}) if uid else _supabase("POST", "", {"email": email, "password": w, "email_confirm": True})
        if r.status_code in (200, 201):
            return w
        if r.status_code != 422:
            break
    print("Supabase could not set a login:", r.status_code, r.text[:200], flush=True)
    bad("The sign-in service did not accept this. Nothing was changed here.", 502)


def _able():
    if not auth.MANAGE:
        bad("Add SUPABASE_SECRET_KEY in Railway first")


def _give(c, email, who, did):
    word = made_up()
    # from now on only a sign-in with the new password counts
    c.execute("""update cbci.app_user set temp_until=now() + make_interval(hours => %s), signin_after=to_timestamp(%s) where email=%s""", (HOURS, time.time(), email))
    c.execute("delete from cbci.password_ask where email=%s", (email,))
    c.execute("insert into cbci.people_log(who,did,person) values(%s,%s,%s)", (who, did, email))
    return _set_login(c, email, word)   # last, so if this fails nothing above is kept


def _target(c, email, me):
    if email == me:
        bad("This is your own account. Change your password from the menu under your name.")
    p = c.execute("select * from cbci.app_user where email=%s for update", (email,)).fetchone()
    return p or bad("That person is not on the list any more", 404)


def add(body, me):
    _able()
    email, name = str(body.get("email") or "").strip().lower(), re.sub(r"\s+", " ", str(body.get("name") or "")).strip()[:80]
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(email) > 200:
        bad("Enter a valid email")
    with tx() as c:
        if not c.execute("insert into cbci.app_user(email,name,role) values(%s,%s,%s) on conflict do nothing returning 1", (email, name, "admin" if body.get("role") == "admin" else "member")).fetchone():
            bad("That email is already on the list")
        word = _give(c, email, me, "added")
    auth.forget_people()
    return {"password": word}


def new_password(email, me):
    _able()
    with tx() as c:
        _target(c, email, me)
        word = _give(c, email, me, "gave a new password to")
    auth.forget_people()
    return {"password": word}


THINGS = """select (select count(*) from cbci.play_list where owner=%(e)s) lists, (select count(*) from cbci.saved_view where owner=%(e)s and not shared) views,
                   (select count(*) from cbci.saved_view where owner=%(e)s and shared) shared"""


def things(email):
    """What goes and what stays when this person is deleted. Only numbers: the lists themselves are private."""
    with read() as c:
        return c.execute(THINGS, {"e": email}).fetchone()


def delete(email, typed, me):
    _able()
    if typed.strip().lower() != email:
        bad("Type the email exactly to confirm")
    with tx() as c:
        _target(c, email, me)
        c.execute("delete from cbci.play_list where owner=%s", (email,))
        c.execute("delete from cbci.saved_view where owner=%s and not shared", (email,))
        for t, col in (("password_ask", "email"), ("ask_day", "who"), ("app_user", "email")):
            c.execute(f"delete from cbci.{t} where {col}=%s", (email,))
        c.execute("insert into cbci.people_log(who,did,person) values(%s,'deleted',%s)", (me, email))
        if auth.MODE != "local":   # last, so if it fails nothing above is kept
            uid = _find(email)
            if uid and _supabase("DELETE", "/" + uid).status_code not in (200, 204, 404):
                bad("The sign-in service could not delete this login. Nothing was changed.", 502)
    auth.forget_people()
    return {"ok": True}


_asked: list = []


def forgot(email):
    """Anyone can send this, so it never says whether the email has an account, and too many at once are dropped."""
    now, email = time.time(), str(email or "").strip().lower()[:200]
    _asked[:] = [t for t in _asked if t > now - 3600]
    if len(_asked) < 60 and auth.MANAGE:
        _asked.append(now)
        with tx() as c:
            c.execute("""insert into cbci.password_ask(email) select email from cbci.app_user where email=%s and active
                         on conflict(email) do update set at=now(), quiet_until=null where cbci.password_ask.quiet_until < now()""", (email,))
    return {"ok": True}


def ignore(email):
    with tx() as c:
        c.execute("update cbci.password_ask set quiet_until=now() + interval '1 hour' where email=%s", (email,))
    return {"ok": True}


ASKS = "(select count(*) from cbci.password_ask where quiet_until is null)"
PAGE = """(select coalesce(json_agg(json_build_object('email',a.email,'name',u.name,'at',a.at) order by a.at),'[]') from cbci.password_ask a join cbci.app_user u using(email) where a.quiet_until is null) asks,
          (select coalesce(json_agg(x),'[]') from (select at,who,did,person from cbci.people_log order by id desc limit 8) x) people_log"""


def choose(u, token, word):
    """The person's own password, after one from the Admin. It is passed on and never kept."""
    if not u["temp_until"]:
        bad("Change your password from the menu under your name")
    if not 10 <= len(word) <= 72:
        bad("Use 10 or more characters")
    if auth.MODE == "local":
        with read() as c:
            old = c.execute("select password_hash from cbci.app_user where email=%s", (u["email"],)).fetchone()["password_hash"]
        if auth.hash_password(word, old.split("$")[0]) == old:
            bad("Choose a different one from the one your Admin gave you")
    else:
        try:
            r = _web.put(auth.SUPABASE_URL + "/auth/v1/user", json={"password": word}, headers={"apikey": auth.KEY, "Authorization": "Bearer " + token})
        except httpx.HTTPError:
            bad("The sign-in service did not answer. Try again in a minute.", 502)
        if r.status_code != 200:
            try:
                j = r.json()
            except ValueError:
                j = {}
            bad(str(j.get("msg") or j.get("message") or j.get("error_description") or "That password was not accepted. Try another one.")[:200])
    with tx() as c:
        if auth.MODE == "local":
            c.execute("update cbci.app_user set password_hash=%s where email=%s", (auth.hash_password(word), u["email"]))
        # the page signs in again with the new one; whoever else used the Admin's password is out
        c.execute("update cbci.app_user set temp_until=null, signin_after=to_timestamp(%s) where email=%s", (time.time(), u["email"]))
    auth.forget_people()
    return {"email": u["email"]}
