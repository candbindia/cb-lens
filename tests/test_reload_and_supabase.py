"""1) Re-uploading a data file keeps team edits. 2) Supabase login mode, against a stand-in auth service.
Uses its own throwaway database. Run from the project folder."""
import json, os, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import openpyxl, psycopg
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADMIN_URL = "postgresql://postgres@127.0.0.1:5433/postgres"
URL = "postgresql://postgres@127.0.0.1:5433/cbci_reload"
with psycopg.connect(ADMIN_URL, autocommit=True) as c:
    c.execute("drop database if exists cbci_reload with (force)"); c.execute("create database cbci_reload")
fails = 0
def check(name, ok, info=""):
    global fails
    print(("PASS " if ok else "FAIL ") + name, info); fails += not ok

HEAD = ["S.NO.", "Legal Entity Name", "CIN / Entity ID", "Incorporation Date", "Entity Type", "Class", "Status at Registrar", "District", "City",
        "PIN Code", "Registered Address", "Email(s)", "Listed?", "Sector (Practice Area)", "Sub-sector (Feed)", "Authorized Capital (INR)",
        "Paid-up Capital (INR)", "Revenue (INR)", "Net Profit (INR)", "EBITDA (INR)", "Financials As On", "Employees", "Active Loans",
        "Loans Outstanding (INR)", "Credit Rating", "Industry Classification (NIC)", "Auditor(s)", "Website", "Tracxn Profile"]
tmp = tempfile.mkdtemp()
def workbook(name, rows):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "TN DATABASE"
    for _ in range(4): ws.append([])
    ws.append(HEAD)
    for r in rows: ws.append([r.get(h) for h in HEAD])
    p = f"{tmp}/{name}.xlsx"; wb.save(p); return p
def co(cin, name, city, rev): return {"CIN / Entity ID": cin, "Legal Entity Name": name, "City": city, "Revenue (INR)": rev,
                                      "Status at Registrar": "Active", "District": "Nilgris", "Sector (Practice Area)": "Retail, Auto"}
def load(path):
    out = subprocess.run([sys.executable, "load.py", "--admin", "admin@cbci.test", "--master", path], cwd=ROOT + "/backend",
                         env={**os.environ, "DATABASE_URL": URL}, capture_output=True, text=True)
    if out.returncode: print(out.stderr); raise SystemExit(1)
    return out.stdout.strip()
load(workbook("a", [co("U10001TN2020PTC000001", "ALPHA", "Ooty", 100), co("U10002TN2020PTC000002", "BETA", "Coonoor", 200)]))
q = lambda sql: psycopg.connect(URL, autocommit=True).execute(sql).fetchall()
with psycopg.connect(URL, autocommit=True) as c:  # what an edit in the app records
    c.execute("update cbci.company set city='Team City', revenue=555, overrides='{city,revenue}', custom='{\"c1_x\":\"keep\"}' where cin='U10001TN2020PTC000001'")
print(load(workbook("b", [co("U10001TN2020PTC000001", "ALPHA RENAMED", "New City", 999), co("U10002TN2020PTC000002", "BETA", "Gudalur", 200), co("U10003TN2020PTC000003", "GAMMA", "Ooty", 1)])))
r = q("select name, city, revenue, custom->>'c1_x', district from cbci.company where cin='U10001TN2020PTC000001'")[0]
check("team edits and team column survive a re-upload", r[:4] == ("ALPHA RENAMED", "Team City", 555, "keep"), r)
check("district spelling is merged", r[4] == "Nilgiris")
check("untouched rows update, new rows arrive", q("select city from cbci.company where cin='U10002TN2020PTC000002'")[0][0] == "Gudalur" and q("select count(*) from cbci.company")[0][0] == 3)
check("differences are listed", sorted(x[0] for x in q("select field from cbci.conflict")) == ["city", "revenue"])

# stand-in for Supabase Auth
calls = {"password": 0, "refresh_token": 0}
PW = {}   # passwords people changed; everyone starts with stand-in-pass
class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, body):
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("Access-Control-Allow-Headers", "apikey,content-type,authorization"); self.send_header("Access-Control-Allow-Methods", "GET,POST,PUT")
        self.end_headers(); self.wfile.write(json.dumps(body).encode())
    def do_OPTIONS(self): self.send(200, {})
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        grant = self.path.split("grant_type=")[1]
        if grant == "password" and body.get("password") != PW.get(body.get("email"), "stand-in-pass"): return self.send(400, {"error_description": "Invalid login credentials"})
        calls[grant] += 1
        email = body.get("email") or body["refresh_token"].split(":")[1]
        self.send(200, {"access_token": "tok:" + email, "refresh_token": "ref:" + email, "expires_in": 62})
    def do_PUT(self):
        t = self.headers.get("Authorization", "")[7:]; body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if not t.startswith("tok:"): return self.send(401, {})
        PW[t[4:]] = body["password"]; self.send(200, {})
    def do_GET(self):
        t = self.headers.get("Authorization", "")[7:]
        if not t.startswith("tok:"): return self.send(401, {})
        self.send(200, {"email": t[4:], "email_confirmed_at": None if "unconfirmed" in t else "2026-01-01"})
fake = ThreadingHTTPServer(("127.0.0.1", 9999), Fake); threading.Thread(target=fake.serve_forever, daemon=True).start()
server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8001", "--log-level", "warning"], cwd=ROOT + "/backend",
    env={**os.environ, "DATABASE_URL": URL, "AUTH_MODE": "supabase", "SUPABASE_URL": "http://127.0.0.1:9999", "SUPABASE_PUBLISHABLE_KEY": "stand-in"})
try:
    time.sleep(2)
    with sync_playwright() as p:
        b = p.chromium.launch()
        def sign_in(email, pw="stand-in-pass"):
            page = b.new_page(); page.goto("http://127.0.0.1:8001")
            page.fill("input[type=email]", email); page.fill("input[type=password]", pw); page.click("button:has-text('Sign in')")
            return page
        x = sign_in("admin@cbci.test", "nope"); x.wait_for_selector("[role=alert]"); check("wrong password message", "Invalid" in x.inner_text("[role=alert]"))
        x = sign_in("stranger@cbci.test"); x.wait_for_timeout(1500); check("signed in at Supabase but not invited: no access", x.locator("nav").count() == 0)
        a = sign_in("admin@cbci.test"); a.wait_for_selector("nav"); check("Supabase-mode sign in", True)
        a.wait_for_timeout(7000); check("session is renewed automatically", calls["refresh_token"] >= 1 and a.locator("nav").count() == 1, calls)
        # a person changes their own password
        blocked = []; a.on("console", lambda m: blocked.append(m.text) if "Content Security Policy" in m.text else None)
        def change(now, new, again=None):
            a.click(".me button"); a.click("button:has-text('Change password')")
            for l, v in (("Current password", now), ("New password", new), ("New password again", again or new)): a.get_by_label(l, exact=True).fill(v)
            a.click("dialog .primary"); a.wait_for_timeout(700)
        change("wrong-one", "a-new-pass-1"); check("wrong current password refused", "not right" in a.inner_text("dialog [role=alert]")); a.keyboard.press("Escape")
        change("stand-in-pass", "a-new-pass-1", "a-new-pass-2"); check("two different new passwords refused", "not the same" in a.inner_text("dialog [role=alert]")); a.click("dialog button:has-text('Cancel')")
        change("stand-in-pass", "a-new-pass-1"); check("password changed", a.locator("dialog").count() == 0 and PW.get("admin@cbci.test") == "a-new-pass-1")
        x = sign_in("admin@cbci.test"); x.wait_for_selector("[role=alert]"); y = sign_in("admin@cbci.test", "a-new-pass-1"); y.wait_for_selector("nav"); check("only the new one works", True)
        a.click("nav button:has-text('Admin')"); a.click("nav button:has-text('Differences')"); a.wait_for_selector("button:has-text('Use file')")
        a.locator(".diff", has_text="Revenue").locator("button:has-text('Use file')").click(); a.wait_for_timeout(1000)
        a.locator(".diff", has_text="City").locator("button:has-text('Keep ours')").click(); a.wait_for_timeout(1000)
        r = q("select city, revenue, overrides from cbci.company where cin='U10001TN2020PTC000001'")[0]
        check("Admin resolves differences", r == ("Team City", 999, ["city"]) and not q("select 1 from cbci.conflict"), r)
        a.click("nav button:has-text('People')"); a.get_by_label("Email", exact=True).fill("new@cbci.test"); a.click("button:has-text('Add person')"); a.wait_for_timeout(1000)
        check("Admin adds a person", q("select role from cbci.app_user where email='new@cbci.test'") == [("member",)])
        check("unconfirmed email refused", sign_in("unconfirmed@cbci.test").locator("nav").count() == 0)
        check("the page's safety rules block nothing it needs", not blocked, blocked)
        b.close()
finally:
    server.terminate(); server.wait(); fake.shutdown()
print("FAILED" if fails else "ALL PASSED")
