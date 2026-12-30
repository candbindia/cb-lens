"""Being fast must not mean showing old data. Run it with the app on http://localhost:8000 and a TEST database:
   DATABASE_URL=postgresql://... python tests/test_speed.py"""
import os, sys, time
from pathlib import Path
import httpx, psycopg
from playwright.sync_api import sync_playwright
os.environ.setdefault("AUTH_MODE", "local")
if not any(h in os.environ.get("DATABASE_URL", "") for h in ("localhost", "127.0.0.1")): sys.exit("Only on a test database on this computer")
sys.path.insert(0, str(Path(__file__).parents[1] / "backend"))
B, bad = "http://localhost:8000", []
def check(name, ok, info=""):
    print("PASS" if ok else "FAIL", name, info if not ok else ""); ok or bad.append(name)
db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
one = lambda q, *a: db.execute(q, a).fetchone()
def client(who):
    t = httpx.post(B + "/api/login", json={"email": f"{who}@cbci.test", "password": f"local-test-{who}"}).json()["token"]
    return httpx.Client(base_url=B + "/api", headers={"Authorization": "Bearer " + t}, timeout=60)
admin, member = client("admin"), client("member")

# ---- how many times each page goes to the database
from app import auth, main
trips, plain = [], psycopg.Connection.execute
psycopg.Connection.execute = lambda self, *a, **k: (trips.append(1), plain(self, *a, **k))[1]
cid, *was = one("""select id, city, pin, website, employees from cbci.company where revenue>0 and profit>0 and sectors<>'{}' and status='Active' and overrides='{}'
                  and not exists (select 1 from cbci.codissia k where k.company_id=company.id) order by id limit 1""")
start = one("select coalesce(max(id),0) from cbci.history")[0]
me = {"email": "admin@cbci.test", "name": "", "role": "admin", "can_export": True}
snap = admin.get("/snapshot").json(); snap["version"] = one("select max(version) from cbci.company")[0]
def cost(name, most, f):
    trips.clear(); f(); n = len(trips); check(f"{name}: at most {most} trips", n <= most, n)
cost("company page", 2, lambda: main.company(cid, None, me)); cost("its sector", 2, lambda: main.compare_company(cid, None, None, False, False, me))
cost("nothing new", 1, lambda: main.changes(snap["version"], snap["dataset"], me)); cost("pipeline", 1, lambda: main.ipo(me)); cost("listings", 1, lambda: main.listings(me)); cost("admin", 1, lambda: main.admin_page(me))
v = one("select version from cbci.company where id=%s", cid)[0]
cost("saving four fields", 3, lambda: main.edit(cid, {"version": v, "changes": {"city": "Fast City", "pin": "600001", "website": "fast.example", "employees": 77}}, me))
rows = db.execute("select field, new from cbci.history where id>%s order by id", (start,)).fetchall()
check("each field has its own line in the history, in order", [r[0] for r in rows] == ["city", "pin", "website", "employees"], rows)
check("the team holds all four", set(one("select overrides from cbci.company where id=%s", cid)[0]) == {"city", "pin", "website", "employees"})
figs = [{"metric": m, "year": y, "value": 10 + y} for m in ("revenue", "ebitda", "pat", "networth", "nta", "debt") for y in (0, 1, 2)]
cost("saving 18 three-year figures", 7, lambda: main.start_figures(cid, {"figures": figs}, me))
check("all 18 saved and recorded", one("select count(*) from cbci.history where id>%s and field like 'fin.%%'", start)[0] == 18 and one("select fin->'debt' from cbci.codissia where company_id=%s", cid)[0] == [10, 11, 12])
r = admin.patch(f"/companies/{cid}", json={"version": 1, "changes": {"city": "Old copy"}}); check("an old copy still can't overwrite", r.status_code == 409)
before = one("select max(id) from cbci.history")[0]; v = one("select version from cbci.company where id=%s", cid)[0]
r = admin.patch(f"/companies/{cid}", json={"version": v, "changes": {"city": "Half", "employees": "lots"}})
check("one wrong field saves none", r.status_code == 400 and one("select city from cbci.company where id=%s", cid)[0] == "Fast City" and one("select max(id) from cbci.history")[0] == before)
for h in db.execute("select id from cbci.history where id>%s and field like 'fin.revenue.%%'", (start,)).fetchall()[:1]: check("undo of a figure", admin.post(f"/history/{h[0]}/undo").status_code == 200 and one("select fin->'revenue'->0 from cbci.codissia where company_id=%s", cid)[0] is None)

# ---- access is taken away at once, although the server remembers people for a moment
check("a member gets in", member.get("/me").status_code == 200)
person = {"email": "member@cbci.test", "name": "Test Member", "role": "member", "can_export": False}
admin.post("/admin/users", json={**person, "active": False}); check("and is out the moment an Admin says so", member.get("/me").status_code == 403)
admin.post("/admin/users", json={**person, "active": True}); check("and back in", member.get("/me").status_code == 200)
r = httpx.get(B + "/"); a = next(x.split('"')[0] for x in r.text.split('src="')[1:]); check("the page is always checked, its files are kept", r.headers["cache-control"] == "no-cache" and "immutable" in httpx.get(B + a).headers["cache-control"])

# ---- the database closes every line, as an online one does with quiet lines
cut = lambda: db.execute("select pg_terminate_backend(pid) from pg_stat_activity where datname=current_database() and pid<>pg_backend_pid()").fetchall()
for what, f in (("a page", lambda: admin.get(f"/companies/{cid}")), ("a save", lambda: admin.patch(f"/companies/{cid}", json={"version": one("select version from cbci.company where id=%s", cid)[0], "changes": {"city": "After a cut"}})),
                ("signing in", lambda: httpx.post(B + "/api/login", json={"email": "member@cbci.test", "password": "local-test-member"}, timeout=60)), ("the list", lambda: admin.get("/snapshot"))):
    cut(); t = time.time(); r = f(); took = time.time() - t; check(f"{what} still works, without a long wait", r.status_code == 200 and took < 2, (r.status_code, round(took, 2)))
check("the save was made once", one("select count(*) from cbci.history where id>%s and new='\"After a cut\"'", start)[0] == 1)

# ---- in the browser
with sync_playwright() as p:
    b = p.chromium.launch()
    def person_in(who):
        a = b.new_context(viewport={"width": 1366, "height": 900}).new_page(); a.on("pageerror", lambda e: check("no errors on the page", False, e)); a.goto(B)
        a.fill("input[type=email]", f"{who}@cbci.test"); a.fill("input[type=password]", f"local-test-{who}"); a.keyboard.press("Enter"); a.wait_for_selector(".count", timeout=60000); return a
    cin, name = one("select cin, name from cbci.company where id=%s", cid)
    def open_it(a):
        a.fill("header input", cin); a.wait_for_selector(".count:text-is('1 company')") if a.locator(".count:text-is('1 company')").count() else a.wait_for_timeout(500)
        a.locator(".body button.name").first.click(); a.wait_for_selector("#p-contacts")
    a, m = person_in("admin"), person_in("member"); open_it(a); open_it(m)
    m.keyboard.press("Escape"); m.wait_for_selector(".count")
    save = lambda: a.locator(".acts .btn.primary").click()
    # every answer is held back a little, so waiting can be seen
    slow = lambda route: (time.sleep(.5), route.continue_())
    a.route("**/api/companies/**", slow)
    a.click(".acts button:has-text('Edit')"); a.get_by_label("City", exact=True).fill("Newer City"); save()
    a.wait_for_timeout(300); check("the button pressed shows it is working", a.locator(".acts .btn.primary[aria-busy=true]").count() == 1 or a.locator(".wait").count() == 1)
    a.wait_for_selector("#p-contacts"); check("own change shows at once", "Newer City" in a.inner_text("#p-contacts")); a.wait_for_timeout(1500)
    check("nothing keeps spinning", a.locator("[aria-busy=true]").count() == 0 and a.locator(".wait").count() == 0)
    a.unroute("**/api/companies/**")
    m.wait_for_timeout(5600); m.locator(".body button.name").first.click(); m.wait_for_selector("#p-contacts"); m.wait_for_timeout(900)
    check("a page seen before is brought up to date", "Newer City" in m.inner_text("#p-contacts"), m.inner_text("#p-contacts")[:120])
    # a remembered page is shown, Edit is pressed, and only then does a colleague's newer version arrive
    m.keyboard.press("Escape"); m.wait_for_selector(".count"); m.route("**/api/changes**", lambda r: r.abort())
    v = one("select version from cbci.company where id=%s", cid)[0]; admin.patch(f"/companies/{cid}", json={"version": v, "changes": {"pin": "600099"}})
    m.wait_for_timeout(4200); m.route(f"**/api/companies/{cid}", lambda r: (time.sleep(1.2), r.continue_()))
    m.locator(".body button.name").first.click(); m.click(".acts button:has-text('Edit')"); m.get_by_label("City", exact=True).fill("Typed City"); m.wait_for_timeout(2600)
    check("what was typed is kept, and the newer value comes in", m.get_by_label("City", exact=True).input_value() == "Typed City" and m.get_by_label("PIN code", exact=True).input_value() == "600099", m.get_by_label("PIN code", exact=True).input_value())
    m.unroute(f"**/api/companies/{cid}"); m.locator(".acts .btn.primary").click(); m.wait_for_selector("#p-contacts"); check("and saves without a clash", one("select city from cbci.company where id=%s", cid)[0] == "Typed City")
    # nothing stays behind after signing out
    asked = []; m.unroute("**/api/changes**"); m.click(".me > button"); m.click("button:has-text('Sign out')"); m.wait_for_selector("input[type=password]")
    m.on("request", lambda r: asked.append(r.url)); m.fill("input[type=email]", "admin@cbci.test"); m.fill("input[type=password]", "local-test-admin"); m.keyboard.press("Enter"); m.wait_for_selector(".count", timeout=60000); open_it(m)
    check("the next person's pages are fetched again", any(u.endswith(f"/companies/{cid}") for u in asked) and any("/snapshot" in u for u in asked))
    # resting on a name fetches its page ahead
    m.keyboard.press("Escape"); m.wait_for_selector(".count"); m.fill("header input", ""); m.wait_for_timeout(600); asked.clear(); m.locator(".body button.name").nth(2).hover(); m.wait_for_timeout(900)
    n = len([u for u in asked if "/companies/" in u]); m.locator(".body button.name").nth(2).click(); m.wait_for_selector("#p-contacts"); check("pointing at a company fetches it once, not twice", n == 2 and len([u for u in asked if "/companies/" in u]) == 2, asked)
    b.close()

db.execute("delete from cbci.codissia where company_id=%s", (cid,)); db.execute("delete from cbci.history where id>%s", (start,))
db.execute("update cbci.company set city=%s, pin=%s, website=%s, employees=%s, overrides='{}' where id=%s", (*was, cid))
print("ALL PASSED" if not bad else f"{len(bad)} FAILED: {bad}"); sys.exit(bool(bad))
