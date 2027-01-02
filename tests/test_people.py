"""People and passwords inside the app: forgotten password, new password, add, delete. With a stand-in for Supabase, and in local mode.
Uses its own throwaway database. Run from the project folder."""
import base64, json, os, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import httpx, psycopg
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT + "/backend")
URL, bad, shots = "postgresql://postgres@127.0.0.1:5433/cbci_people", [], os.environ.get("SHOTS")
def check(name, ok, info=""):
    print("PASS" if ok else "FAIL", name, "" if ok else info); ok or bad.append(name)
with psycopg.connect("postgresql://postgres@127.0.0.1:5433/postgres", autocommit=True) as c: c.execute("drop database if exists cbci_people with (force)"); c.execute("create database cbci_people")
db = psycopg.connect(URL, autocommit=True); db.execute(open(ROOT + "/backend/schema.sql").read()); q = lambda s, *a: db.execute(s, a or None).fetchall()
db.execute("insert into cbci.company(cin,name,district,revenue,version) values('U1','ALPHA MILLS','Erode',5e8,1)"); db.execute("insert into cbci.setting values('dataset_id','\"x\"') on conflict do nothing")
def person(email, name, role="member"): db.execute("insert into cbci.app_user(email,name,role) values(%s,%s,%s)", (email, name, role))
person("boss@cbci.test", "Dinesh", "admin"); person("priya@cbci.test", "Priya"); person("vikram@cbci.test", "Vikram")

# ---------- a stand-in for Supabase, with the part that needs the secret key
LOGINS = {e: {"id": f"id-{i}", "email": e, "pw": "old-password-1"} for i, e in enumerate(("boss@cbci.test", "priya@cbci.test", "vikram@cbci.test"))}
state, calls = {"down": False, "strict": False, "needs_both": False}, []
b64 = lambda x: base64.urlsafe_b64encode(json.dumps(x).encode()).decode().rstrip("=")
def token(email, at=None): return f"h.{b64({'email': email, 'iat': int(time.time()), 'amr': [{'method': 'password', 'timestamp': int(at or time.time())}]})}.s"
def who(t):
    try: x = t.split(".")[1]; return json.loads(base64.urlsafe_b64decode(x + "=" * (-len(x) % 4)))["email"]
    except Exception: return None
class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, body=None):
        self.send_response(code); [self.send_header(k, v) for k, v in (("Content-Type", "application/json"), ("Access-Control-Allow-Origin", "*"), ("Access-Control-Allow-Headers", "apikey,content-type,authorization"), ("Access-Control-Allow-Methods", "GET,POST,PUT"))]; self.end_headers(); self.wfile.write(json.dumps(body or {}).encode())
    def body(self): return json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
    def admin(self):
        calls.append((self.command, self.path)); key, a = self.headers.get("apikey"), self.headers.get("Authorization")
        if state["down"]: self.send(500); return False
        if key != "sb_secret_test" or state["needs_both"] and not a or a and a != "Bearer " + key: self.send(401); return False
        return True
    def do_OPTIONS(self): self.send(200)
    def do_GET(self):
        if "/admin/users" in self.path: return self.admin() and self.send(200, {"users": [{"id": u["id"], "email": u["email"]} for u in LOGINS.values()]})
        e = who(self.headers.get("Authorization", "")[7:]); self.send(200, {"email": e, "email_confirmed_at": "2026-01-01"}) if e in LOGINS else self.send(401)
    def weak(self, pw): return state["strict"] and pw == pw.lower()
    def do_POST(self):
        b = self.body()
        if "/admin/users" in self.path:
            if not self.admin(): return
            if self.weak(b["password"]): return self.send(422, {"error_code": "weak_password"})
            LOGINS[b["email"]] = {"id": "id-" + b["email"], "email": b["email"], "pw": b["password"]}; return self.send(200, {"id": "x"})
        e = b.get("email"); u = LOGINS.get(e)
        if "refresh" in self.path or not u or u["pw"] != b.get("password"): return self.send(400, {"error_description": "Invalid login credentials"})
        self.send(200, {"access_token": token(e), "refresh_token": "r", "expires_in": 3600})
    def do_PUT(self):
        b = self.body()
        if "/admin/users" in self.path:
            if not self.admin(): return
            if self.weak(b["password"]): return self.send(422, {"error_code": "weak_password"})
            next(u for u in LOGINS.values() if u["id"] == self.path.split("/")[-1])["pw"] = b["password"]; return self.send(200)
        u = LOGINS.get(who(self.headers["Authorization"][7:]))
        if b["password"] == u["pw"]: return self.send(422, {"msg": "New password should be different from the old password."})
        u["pw"] = b["password"]; self.send(200)
    def do_DELETE(self):
        if self.admin(): [LOGINS.pop(k) for k, u in list(LOGINS.items()) if u["id"] == self.path.split("/")[-1]]; self.send(200)
fake = ThreadingHTTPServer(("127.0.0.1", 9998), Fake); threading.Thread(target=fake.serve_forever, daemon=True).start()
B = "http://127.0.0.1:8012"
def start(**env):
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8012"], cwd=ROOT + "/backend", env={**os.environ, "DATABASE_URL": URL, **env}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for _ in range(80):
        try: httpx.get(B + "/api/config"); return p
        except httpx.HTTPError: time.sleep(.25)
    print(p.communicate(timeout=5)[0][-1500:]); sys.exit("the app did not start")
SUPA = {"AUTH_MODE": "supabase", "SUPABASE_URL": "http://127.0.0.1:9998", "SUPABASE_PUBLISHABLE_KEY": "pub", "SUPABASE_SECRET_KEY": "sb_secret_test"}
def as_(e, at=None): return httpx.Client(base_url=B + "/api", headers={"Authorization": "Bearer " + token(e, at)}, timeout=30)
app = start(**SUPA)
try:
    boss, old = as_("boss@cbci.test"), as_("priya@cbci.test", time.time() - 600); ask = lambda e: httpx.post(B + "/api/forgot", json={"email": e})
    # ---------- the server
    check("the secret key is never given out", "sb_secret" not in httpx.get(B + "/api/config").text + boss.get("/me").text + boss.get("/admin").text and httpx.get(B + "/api/config").json()["manage"] is True)
    a, b = ask("priya@cbci.test"), ask("nobody@cbci.test"); check("asking looks the same with and without an account", a.text == b.text and a.status_code == b.status_code == 200); check("only a real person is listed", [x["email"] for x in boss.get("/admin").json()["asks"]] == ["priya@cbci.test"] and boss.get("/me").json()["asks"] == 1); check("a member isn't told", "asks" not in old.get("/me").json())
    ask("priya@cbci.test"); check("asking twice is one request", len(boss.get("/admin").json()["asks"]) == 1); boss.post("/admin/people/ignore", json={"email": "priya@cbci.test"}); ask("priya@cbci.test"); check("ignored for an hour", boss.get("/admin").json()["asks"] == []); db.execute("update cbci.password_ask set quiet_until=now()-interval '1 minute'"); ask("priya@cbci.test"); check("then it can be asked again", len(boss.get("/admin").json()["asks"]) == 1)
    for path, body in (("", {"email": "x@y.zz"}), ("/password", {"email": "vikram@cbci.test"}), ("/delete", {"email": "vikram@cbci.test", "typed": "vikram@cbci.test"}), ("/things", {"email": "vikram@cbci.test"}), ("/ignore", {"email": "x"})): check(f"only an Admin: people{path}", old.post("/admin/people" + path, json=body).status_code == 403 and httpx.post(B + "/api/admin/people" + path, json=body).status_code == 401)
    check("signed in as before", old.get("/me").status_code == 200)
    r = boss.post("/admin/people/password", json={"email": "priya@cbci.test"}); w = r.json()["password"]; check("a new password", LOGINS["priya@cbci.test"]["pw"] == w and len(w.split("-")) == 4, r.text); check("the request is done", boss.get("/admin").json()["asks"] == [])
    check("whoever was signed in is out", old.get("/me").status_code == 401); t = as_("priya@cbci.test", time.time() + 1)
    check("with it, nothing opens yet", [t.get(p).status_code for p in ("/me", "/snapshot", "/views", "/play")] == [428] * 4 and t.post("/ask", json={"q": "hello there"}).status_code == 428)
    check("the old session can't choose one either", old.post("/password", json={"next": "a-stolen-password"}).status_code == 401); check("too short", t.post("/password", json={"next": "short"}).status_code == 400); r = t.post("/password", json={"next": w}); check("not the same one again", r.status_code == 400 and "different" in r.text, r.text)
    time.sleep(1.1); r = t.post("/password", json={"next": "my-own-password-9"}); check("one's own", r.status_code == 200 and LOGINS["priya@cbci.test"]["pw"] == "my-own-password-9", r.text); t2 = as_("priya@cbci.test", time.time() + 1); check("and everything opens", t2.get("/me").status_code == 200 and t2.get("/play").status_code == 200); check("only after a password from the Admin", t2.post("/password", json={"next": "another-password"}).status_code == 400)
    boss.post("/admin/people/password", json={"email": "priya@cbci.test"}); db.execute("update cbci.app_user set temp_until=now()-interval '1 minute' where email='priya@cbci.test'"); boss.post("/admin/users", json={"email": "vikram@cbci.test", "name": "Vikram", "active": True}); r = as_("priya@cbci.test", time.time() + 2).get("/me"); check("after 24 hours it has run out", r.status_code == 403 and "run out" in r.text, r.text); check("and can't be used to choose one", as_("priya@cbci.test", time.time() + 2).post("/password", json={"next": "my-own-password-9"}).status_code == 403)
    me = boss.post("/admin/people/password", json={"email": "boss@cbci.test"}); check("not for oneself", me.status_code == 400 and boss.post("/admin/people/delete", json={"email": "boss@cbci.test", "typed": "boss@cbci.test"}).status_code == 400)
    # when Supabase doesn't play along, nothing here changes
    db.execute("update cbci.app_user set temp_until=null, signin_after=null"); boss.post("/admin/users", json={"email": "vikram@cbci.test", "name": "Vikram", "active": True}); n = len(q("select 1 from cbci.people_log")); state["down"] = True
    codes = [boss.post("/admin/people/password", json={"email": "vikram@cbci.test"}).status_code, boss.post("/admin/people", json={"email": "late@cbci.test"}).status_code, boss.post("/admin/people/delete", json={"email": "vikram@cbci.test", "typed": "vikram@cbci.test"}).status_code]; state["down"] = False
    check("the service is down: nothing half done", codes == [502] * 3 and q("select temp_until from cbci.app_user where email='vikram@cbci.test'") == [(None,)] and not q("select 1 from cbci.app_user where email='late@cbci.test'") and len(q("select 1 from cbci.people_log")) == n, codes)
    state["strict"] = True; w = boss.post("/admin/people/password", json={"email": "vikram@cbci.test"}).json()["password"]; state["strict"] = False; check("a project that wants a capital letter", w[0].isupper() and LOGINS["vikram@cbci.test"]["pw"] == w, w)
    state["needs_both"] = True; check("a service that wants the key in both places", boss.post("/admin/people/password", json={"email": "vikram@cbci.test"}).status_code == 200); state["needs_both"] = False
    boss.post("/admin/people", json={"email": "New@cbci.test ", "name": "Meena"}); check("added here and there at once", "new@cbci.test" in LOGINS and q("select name,role,can_export from cbci.app_user where email='new@cbci.test'") == [("Meena", "member", False)]); check("not twice, and not a wrong email", boss.post("/admin/people", json={"email": "new@cbci.test"}).status_code == 400 and boss.post("/admin/people", json={"email": "nope"}).status_code == 400)
    # ---------- deleting
    for o in ("vikram@cbci.test", "priya@cbci.test"):
        db.execute("insert into cbci.play_list(owner,name,filename,columns) values(%s,'L','f','[]')", (o,)); db.execute("insert into cbci.saved_view(owner,name,shared,state) values(%s,'mine',false,'{}'),(%s,'ours',true,'{}')", (o, o))
    db.execute("insert into cbci.history(company_id,field,user_email) values(1,'city','vikram@cbci.test')"); d = lambda typed: boss.post("/admin/people/delete", json={"email": "vikram@cbci.test", "typed": typed})
    check("says what goes, in numbers only", boss.post("/admin/people/things", json={"email": "vikram@cbci.test"}).json() == {"lists": 1, "views": 1, "shared": 1}); check("the email has to be typed", d("vikram").status_code == 400 and "vikram@cbci.test" in LOGINS)
    v = as_("vikram@cbci.test", time.time() + 5); check("deleted", d("Vikram@cbci.test ").status_code == 200 and "vikram@cbci.test" not in LOGINS and not q("select 1 from cbci.app_user where email='vikram@cbci.test'")); check("out at once", v.get("/me").status_code in (401, 403))
    check("private things go, the rest stays", q("select owner,name from cbci.saved_view order by 1,2") == [("priya@cbci.test", "mine"), ("priya@cbci.test", "ours"), ("vikram@cbci.test", "ours")] and q("select owner from cbci.play_list") == [("priya@cbci.test",)] and len(q("select 1 from cbci.history where user_email='vikram@cbci.test'")) == 1); check("written down, without a password", q("select who,did,person from cbci.people_log order by id desc limit 1") == [("boss@cbci.test", "deleted", "vikram@cbci.test")] and w not in str(q("select * from cbci.people_log")))
    for i in range(70): ask(f"flood{i}@cbci.test")
    check("a flood of requests is dropped quietly", ask("priya@cbci.test").status_code == 200 and boss.get("/me").json()["asks"] == 0); check("the new tables are closed to the public API", q("select count(*) from pg_class where relname in ('password_ask','people_log') and relrowsecurity")[0][0] == 2)
    app.terminate(); log = app.communicate()[0]; check("no password or key in the log", "sb_secret" not in log and w not in log and "my-own" not in log, log[-300:]); app = start(**SUPA)

    # ---------- the screen
    db.execute("update cbci.app_user set temp_until=null, signin_after=null"); LOGINS["priya@cbci.test"]["pw"] = "forgotten-by-priya"
    with sync_playwright() as p:
        br = p.chromium.launch(); new = lambda w=1366, h=800: br.new_context(viewport={"width": w, "height": h}, permissions=["clipboard-read", "clipboard-write"]).new_page(); blocked = []
        def page(w=1366, h=800): x = new(w, h); x.on("pageerror", lambda e: check("no errors on the page", False, e)); x.on("console", lambda m: blocked.append(m.text) if "Content Security" in m.text else None); x.goto(B); return x
        snap = lambda x, n: shots and (x.wait_for_timeout(350), x.screenshot(path=f"{shots}/{n}.png"))
        def enter(x, e, w): x.fill("input[type=email]", e); x.fill("input[type=password]", w); x.keyboard.press("Enter")
        a = page(); enter(a, "boss@cbci.test", "old-password-1"); a.wait_for_selector("nav")
        y = page(); snap(y, "p-sign"); y.click("text=Forgot password?"); snap(y, "p-forgot"); y.fill("input[type=email]", "priya@cbci.test"); y.click("text=Ask my Admin"); y.wait_for_selector("text=Your Admin has been asked"); snap(y, "p-sent"); y.click("text=Back to sign in")
        a.reload(); a.wait_for_selector("nav"); check("the Admin sees it", a.locator("nav .admin em").inner_text() == "1" and a.locator("text=1 password request").is_visible()); a.click("text=1 password request"); a.wait_for_selector("text=Priya needs a new password"); snap(a, "p-people")
        a.click(".ask >> text=Make a new password"); snap(a, "p-sure"); a.click("dialog >> text=Make a new password >> nth=1"); a.wait_for_selector(".word"); w = a.inner_text(".word code"); snap(a, "p-give"); check("shown once", LOGINS["priya@cbci.test"]["pw"] == w, w); a.keyboard.press("Escape"); check("Esc doesn't lose it", a.locator(".word").is_visible()); a.click("dialog >> text=Copy"); check("copied", a.evaluate("navigator.clipboard.readText()") == w and a.locator("text=Copied").is_visible())
        a.click("text=I have passed it on"); check("the request is gone", not a.locator(".ask").count() and not a.locator("nav .admin em").count() and not a.locator(f"text={w}").count())
        enter(y, "priya@cbci.test", w); y.wait_for_selector("text=Choose your own password"); check("nothing of the app shows yet", not y.locator("nav").count()); snap(y, "p-own"); f = y.locator("input[type=password]"); f.nth(0).fill("priyas-own-pass"); f.nth(1).fill("something-else"); y.click("text=Save and continue"); check("two different ones", "not the same" in y.inner_text("[role=alert]"))
        y.reload(); y.wait_for_selector("text=Choose your own password"); check("a reload doesn't get round it", not y.locator("nav").count()); f.nth(0).fill("priyas-own-pass"); f.nth(1).fill("priyas-own-pass"); time.sleep(1); y.click("text=Save and continue"); y.wait_for_selector("nav"); check("and in", LOGINS["priya@cbci.test"]["pw"] == "priyas-own-pass")
        a.get_by_label("Name", exact=True).fill("Kavin"); a.get_by_label("Email", exact=True).fill("kavin@cbci.test"); a.click("text=Add person"); a.wait_for_selector("text=Kavin is added"); k = a.inner_text(".word code"); a.click("text=I have passed it on"); check("added in one place", LOGINS["kavin@cbci.test"]["pw"] == k and a.get_by_label("Role for kavin@cbci.test").is_visible())
        a.get_by_label("Email", exact=True).fill("kavin@cbci.test"); a.click("text=Add person"); a.wait_for_selector(".toast"); check("a repeated email says so", "already" in a.inner_text(".toast"))
        a.get_by_label("Delete priya@cbci.test").click(); a.wait_for_selector("dialog >> text=1 private Playground list and 1 private view"); go = a.locator("dialog .gone"); check("delete waits for the email", go.is_disabled()); a.fill("dialog input", "priya@cbci.test"); snap(a, "p-delete"); check("then it can", go.is_enabled()); go.click(); a.wait_for_selector("text=Priya is deleted"); check("gone from the list", not a.get_by_label("Role for priya@cbci.test").count() and "priya@cbci.test" not in LOGINS); y.wait_for_timeout(5600); check("and her open screen is signed out", not y.locator("nav").count())
        check("no buttons beside yourself", not a.get_by_label("Delete boss@cbci.test").count()); a.click("summary"); check("latest changes", "Dinesh deleted priya@cbci.test" in a.inner_text("details"), a.inner_text("details")); check("the page's safety rules block nothing it needs", not blocked, blocked)
        ask("kavin@cbci.test")
        for ww in (1024, 390, 360):
            a.set_viewport_size({"width": ww, "height": 800}); a.wait_for_timeout(200); wide = a.evaluate("[...document.querySelectorAll('.part *')].filter(e => e.offsetParent && e.getBoundingClientRect().right > innerWidth + 1).map(e => e.className)"); check(f"fits at {ww}", a.evaluate("document.documentElement.scrollWidth <= innerWidth") and not wide, wide); snap(a, f"p{ww}")
            a.get_by_label("Delete kavin@cbci.test").click(); a.wait_for_selector("dialog .sum"); check(f"the box fits at {ww}", a.evaluate("(r => r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight)(document.querySelector('dialog').getBoundingClientRect())")); snap(a, f"pd{ww}"); a.click("dialog button:has-text('Cancel')")
        z = page(390, 844); z.click("text=Forgot password?"); snap(z, "p-forgot390"); br.close()
    # ---------- without the secret key it stays as it was
    app.terminate(); app.communicate(); app = start(**{**SUPA, "SUPABASE_SECRET_KEY": "sb_publishable_oops"}); boss = as_("boss@cbci.test"); check("no key, or the wrong one: off", httpx.get(B + "/api/config").json()["manage"] is False and boss.get("/admin").json()["manage"] is False and boss.post("/admin/people", json={"email": "k@cbci.test"}).status_code == 400 and boss.post("/admin/users", json={"email": "k@cbci.test", "name": "K"}).status_code == 200)
finally:
    app.terminate(); app.communicate()
# ---------- and on one's own PC
import hashlib
def hashed(pw): return "aa$" + hashlib.pbkdf2_hmac("sha256", pw.encode(), b"aa", 200_000).hex()
db.execute("update cbci.app_user set password_hash=%s, temp_until=null, signin_after=null where email='boss@cbci.test'", (hashed("local-boss-pass"),)); app = start(AUTH_MODE="local")
try:
    login = lambda e, w: httpx.post(B + "/api/login", json={"email": e, "password": w}); cl = lambda t: httpx.Client(base_url=B + "/api", headers={"Authorization": "Bearer " + t}, timeout=30)
    boss = cl(login("boss@cbci.test", "local-boss-pass").json()["token"]); w = boss.post("/admin/people", json={"email": "here@cbci.test", "name": "Here"}).json()["password"]; m = cl(login("here@cbci.test", w).json()["token"]); check("local: a first password", m.get("/me").status_code == 428); check("local: a different one", m.post("/password", json={"next": w}).status_code == 400); check("local: one's own", m.post("/password", json={"next": "my-own-local-pass"}).status_code == 200 and cl(login("here@cbci.test", "my-own-local-pass").json()["token"]).get("/me").status_code == 200 and login("here@cbci.test", w).status_code == 401)
    check("local: deleted", boss.post("/admin/people/delete", json={"email": "here@cbci.test", "typed": "here@cbci.test"}).status_code == 200 and login("here@cbci.test", "my-own-local-pass").status_code == 401)
finally:
    app.terminate(); app.communicate(); fake.shutdown()
print("ALL PASSED" if not bad else f"{len(bad)} FAILED: {bad}"); sys.exit(bool(bad))
