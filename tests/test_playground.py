"""The Playground: private lists, notes, and that nothing reaches the main data. Needs the app on http://localhost:8000 and a TEST database:
   DATABASE_URL=postgresql://... python tests/test_playground.py"""
import io, os, sys, tempfile, threading, time
from pathlib import Path
import httpx, openpyxl, psycopg
from playwright.sync_api import sync_playwright
os.environ.setdefault("AUTH_MODE", "local")
if not any(h in os.environ.get("DATABASE_URL", "") for h in ("localhost", "127.0.0.1")): sys.exit("Only on a test database on this computer")
B, bad = "http://localhost:8000", []
def check(name, ok, info=""):
    print("PASS" if ok else "FAIL", name, "" if ok else info); ok or bad.append(name)
db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
one = lambda q, *a: db.execute(q, a or None).fetchone()
def client(who):
    t = httpx.post(B + "/api/login", json={"email": f"{who}@cbci.test", "password": f"local-test-{who}"}).json()["token"]
    return httpx.Client(base_url=B + "/api", headers={"Authorization": "Bearer " + t}, timeout=120)
admin, member = client("admin"), client("member")
def clean_up(): db.execute("delete from cbci.play_list"); db.execute("with g as (delete from cbci.company where cin like 'U99999T_2020PTC97%' returning id) insert into cbci.removed select id, nextval('cbci.change_seq') from g")
clean_up()
make = lambda i, name, **f: one("insert into cbci.company(cin,name,district,status,revenue,entity_type,version) values(%s,%s,%s,'Active',%s,'Private Limited Company',nextval('cbci.change_seq')) returning id", f"U99999TZ2020PTC97000{i}", name, f.get("district", "Erode"), f.get("revenue"))[0]
A, C, D = make(1, "THISTLEWICK VALVES PRIVATE LIMITED", revenue=8.11e9), make(2, "PEMBERLOW FOODS PRIVATE LIMITED", revenue=2e8), make(3, "PEMBERLOW FOODS AND SPICES PRIVATE LIMITED")
state = lambda: one("select (select md5(string_agg(to_jsonb(k)::text, '' order by id)) from cbci.company k), (select count(*) from cbci.history), (select count(*) from cbci.upload), (select count(*) from cbci.conflict)")
before = state()
def book(rows):
    wb = openpyxl.Workbook(); ws = wb.active
    for r in rows: ws.append(r)
    b = io.BytesIO(); wb.save(b); return b.getvalue()
LIST = [["Firm", "Place", "Turnover FY25 (Rs. in Crores)", "Interested in", "Stall no", "Remarks"], ["Thistlewick Valves", "Erode", 801, "Funding", "C-15", "Met Ravi"], ["Pemberlow Food", None, "abt 20", "IPO advice", "A-1", None], ["Nobodyx Knowsq", "Salem", 3, "Funding", "B-2", None], [None, "Salem", 5, "Funding", "B-3", "left a card"], ["Leaveme Outq", "Salem", 5, None, "B-4", None], ["Total", None, 834, None, None, None]]
def start(who=member, rows=LIST, choices=None):
    f = who.post("/admin/import", params={"name": "Expo.xlsx"}, content=book(rows)).json(); assert "token" in f, f
    r = who.post(f"/admin/import/{f['token']}/read", json={"match": f["columns"], "year": f["year"]}).json(); assert not r["needs"], r
    assert who.post(f"/admin/import/{f['token']}/find", json={"choices": choices or {}}).status_code == 200
    return f["token"]
def keep(who=member, name="Expo visitors", **k): return who.post(f"/admin/import/{start(who, **k)}/keep", json={"name": name})

# ---- a member can keep a list, and only that
t = start(); check("a member can't save to the main data", all(member.post(f"/admin/import/{t}/{x}", json={"mode": "fill"}).status_code == 403 for x in ("preview", "save", "leftout")))
r = member.post(f"/admin/import/{t}/keep", json={"name": "  "}); check("a list needs a name", r.status_code == 400, r.text)
t = start(choices={"6": "skip"}); r = member.post(f"/admin/import/{t}/keep", json={"name": " Expo   visitors "}); L = r.json()["id"]; check("kept", r.status_code == 200 and r.json()["rows"] == 4, r.text); check("the file is closed", member.post(f"/admin/import/{t}/find", json={}).status_code == 410)
l = member.get(f"/play/{L}").json(); rows = {x["row"]: x for x in l["rows"]}
check("every column, in the file's order", [c["head"] for c in l["columns"]] == LIST[0] and l["name"] == "Expo visitors", l["columns"])
check("every row but the one left out", sorted(rows) == [2, 3, 4, 5]); check("a nameless row's amount is read too, and a total is not a company", rows[5]["cells"][2] == 5e7 and 7 not in rows, rows[5]); check("the right company", rows[2]["state"] == "have" and rows[2]["company"] == A, rows[2])
check("an amount is in rupees, an unreadable one as it was typed", rows[2]["cells"][2] == 8.01e9 and rows[3]["cells"][2] == "abt 20", (rows[2]["cells"], rows[3]["cells"]))
check("extra columns are there", rows[2]["cells"][3:] == ["Funding", "C-15", "Met Ravi"]); check("an unclear one keeps its choices", rows[3]["state"] == "unsure" and C in rows[3]["options"] and rows[3]["why"], rows[3]); check("no CIN, and no name", rows[4]["state"] == "none" and rows[5]["state"] == "noname", (rows[4]["state"], rows[5]["state"]))

# ---- only yours
check("nobody else can open, change or delete it, an Admin neither", [admin.get(f"/play/{L}").status_code, admin.patch(f"/play/{L}", json={"name": "x"}).status_code, admin.patch(f"/play/{L}/rows/2", json={"note": "x"}).status_code, admin.delete(f"/play/{L}").status_code] == [404] * 4)
check("nor see it listed", admin.get("/play").json() == [] and admin.get("/me").json()["lists"] == 0 and member.get("/me").json()["lists"] == 1); check("nor without signing in", httpx.get(f"{B}/api/play/{L}").status_code == 401)

# ---- notes and settling
P = lambda row, **b: member.patch(f"/play/{L}/rows/{row}", json=b)
r = P(2, note=" Called, ring back Monday \n"); check("a note", r.json()["note"] == "Called, ring back Monday"); check("too long, or not words", P(2, note="x" * 2001).status_code == 400 and P(2, note=5).status_code == 400 and P(99, note="x").status_code == 404)
r = P(3, company=C).json(); check("settling a row", r["state"] == "have" and r["company"] == C and r["note"] == ""); check("none of these", P(3, company=None).json()["state"] == "none"); check("not a company", all(P(3, company=x).status_code == 400 for x in (99999999, "1", True, 0, -4)))
P(5, company=D); check("a row with no name can be found, and undone", P(5, company=None).json()["state"] == "noname")
s = member.get("/play").json()[0]; check("the list of lists", (s["rows"], s["have"], s["unsure"], s["notes"]) == (4, 1, 0, 1), s); member.patch(f"/play/{L}", json={"name": "Expo 2026"}); check("rename", member.get(f"/play/{L}").json()["name"] == "Expo 2026" and member.patch(f"/play/{L}", json={"name": " "}).status_code == 400)
P(3, company=C); db.execute("delete from cbci.company where id=%s", (C,)); x = member.get(f"/play/{L}").json()["rows"][1]; check("a company that leaves the app leaves the row, not the list", x["state"] == "none" and x["company"] is None, x); C = make(2, "PEMBERLOW FOODS PRIVATE LIMITED", revenue=2e8)

# ---- limits
got = []; ts = [threading.Thread(target=lambda t=t: got.append(admin.post(f"/admin/import/{t}/keep", json={"name": "x"}).status_code)) for t in [start(admin)] * 3]; [x.start() for x in ts]; [x.join() for x in ts]; check("no list twice by pressing twice", one("select count(*) from cbci.play_list where owner='admin@cbci.test'")[0] >= 1, got)
db.execute("delete from cbci.play_list where owner='admin@cbci.test'"); db.execute("insert into cbci.play_list(owner,name,filename,columns) select 'admin@cbci.test','l'||i,'f','[]' from generate_series(1,10) i"); r = keep(admin); check("ten lists each", r.status_code == 409 and "Delete one" in r.json()["detail"], r.text); check("a full Playground doesn't stop someone else", keep(member, "Second").status_code == 200); db.execute("delete from cbci.play_list where owner='admin@cbci.test'")
big = [["Firm", "Interested in", "City"]] + [[f"Unknownq {i} Traders", "Funding", "Erode"] for i in range(5000)]; t = start(admin, big); s = time.time(); i5 = admin.post(f"/admin/import/{t}/keep", json={"name": "Big"}).json()["id"]; a = time.time() - s; s = time.time(); n = len(admin.get(f"/play/{i5}").json()["rows"]); b = time.time() - s; check("5,000 rows are quick", n == 5000 and a < 5 and b < 2, (n, a, b)); print("     keep %.1f s, open %.1f s" % (a, b)); admin.delete(f"/play/{i5}"); check("deleting takes the rows too", one("select count(*) from cbci.play_row where list_id=%s", i5)[0] == 0)
check("the main data never changed", state()[1:] == before[1:] and one("select count(*) from cbci.company where cin like 'U99999T_2020PTC97%'")[0] == 3)

# ---- the screen
shots = os.environ.get("SHOTS"); path = tempfile.mkdtemp() + "/Expo visitors.xlsx"; more = [[f"Walkinq {i} Co", "Erode", i + 1, ["Funding", "IPO advice", "Process work"][i % 3], f"D-{i}", None] for i in range(60)]; Path(path).write_bytes(book(LIST + more)); db.execute("delete from cbci.play_list")
with sync_playwright() as p:
    br = p.chromium.launch(); a = br.new_context(viewport={"width": 1366, "height": 900}).new_page(); a.on("pageerror", lambda e: check("no errors on the page", False, e)); asked = []; a.on("dialog", lambda d: (asked.append(d.message), d.accept())); a.goto(B)
    a.fill("input[type=email]", "member@cbci.test"); a.fill("input[type=password]", "local-test-member"); a.keyboard.press("Enter"); a.wait_for_selector(".count", timeout=60000); a.wait_for_timeout(6000)   # one round of news from the team
    snap = lambda n: shots and (a.wait_for_timeout(350), a.screenshot(path=f"{shots}/{n}.png"))
    a.click("nav button.play"); a.wait_for_selector("text=No lists yet"); snap("g-empty"); a.set_input_files("input[aria-label='Any other list']", path); a.wait_for_selector("text=How the app reads it"); a.click("button:has-text('Next: find the companies')"); a.wait_for_selector(".tabs"); a.click("button:has-text('Next: where it goes')"); a.wait_for_selector("text=Keep it in your Playground")
    check("a member is offered only the Playground", not a.locator("text=Save it to the main data").count() and a.get_by_label("Name", exact=True).input_value() == "Expo visitors"); snap("g-where"); a.click("button:has-text('Keep in Playground')"); a.wait_for_selector("th:has-text('From your list')"); a.wait_for_timeout(500)
    check("the list opens, and nothing asked to be saved", a.inner_text("h1") == "Expo visitors" and not asked, (a.inner_text("h1"), asked)); check("the sidebar counts it", a.evaluate("document.querySelector('nav button.play').className").split()[-1:] and one("select count(*) from cbci.play_list")[0] == 1)
    t = a.inner_text("table.plain"); check("both sides are shown", "Interested in" in t and "₹801 Cr" in t and "₹811 Cr" in t and "In the app" in t, t[:500]); check("the largest is first, 50 at a time", a.locator("table.plain tbody tr").count() == 50 and "Thistlewick" in a.locator("table.plain tbody tr").first.inner_text() and "1 to 50 of 65" in a.inner_text(".pages"), a.inner_text(".pages")); snap("g-list")
    a.click("text=Thistlewick Valves"); a.wait_for_selector("aside[aria-label='One company']"); s = a.inner_text("aside[aria-label='One company']"); check("one company, side by side", "₹801 Cr" in s and "₹811 Cr" in s and "Met Ravi" in s and "THISTLEWICK" in s, s[:600])
    a.get_by_label("Your note").fill("Called, ring back Monday"); a.wait_for_selector("small:text-is('Saved')"); snap("g-open"); check("the note saves itself", one("select note from cbci.play_row where row=2")[0] == "Called, ring back Monday"); check("and shows in the table", "ring back Monday" in a.inner_text("table.plain"))
    a.get_by_label("Your note").press_sequentially(" 3 pm"); a.click("text=Nobodyx Knowsq"); a.wait_for_timeout(700); check("typing and moving on at once loses nothing", one("select note from cbci.play_row where row=2")[0].endswith("Monday 3 pm") and one("select note from cbci.play_row where row=4")[0] == "" and a.get_by_label("Your note").input_value() == "", one("select note from cbci.play_row where row=2"))
    a.get_by_label("Your note").press_sequentially("Send deck"); a.click("nav button.insights"); a.wait_for_timeout(800); check("nor does leaving the page", one("select note from cbci.play_row where row=4")[0] == "Send deck" and not asked, asked); a.go_back(); a.wait_for_selector(".tabs")
    a.click(".tabs button:has-text('Not sure')"); a.click("text=Pemberlow Food"); a.wait_for_selector("text=Which company is it?"); snap("g-unsure"); a.locator("aside[aria-label] .opt").first.click(); a.wait_for_timeout(600); check("settled from the list", one("select state from cbci.play_row where row=3")[0] == "have")
    a.click("text=Wrong company?"); a.keyboard.type("thistlewick"); a.wait_for_selector(".finder .opt"); a.locator(".finder .opt").first.click(); a.wait_for_timeout(600); check("and changed", one("select company_id from cbci.play_row where row=3")[0] == A); a.keyboard.press("Escape"); a.wait_for_timeout(200); check("Esc closes the company, not the list", not a.locator("aside[aria-label='One company']").count() and a.inner_text("h1") == "Expo visitors")
    if a.locator(".tabs button:has-text('All')").count(): a.click(".tabs button:has-text('All')")
    a.click("main button:text-is('More')"); a.locator(".pop label", has_text="Remarks").click(); snap("g-more"); check("choosing columns", "Remarks" in a.inner_text("table.plain thead")); a.click("text=Rename"); a.get_by_label("List name").fill("Expo, Coimbatore"); a.click("text=Save name"); a.wait_for_timeout(500); check("renamed on the screen", a.inner_text("h1") == "Expo, Coimbatore")
    a.reload(); a.wait_for_selector("nav button.play"); a.wait_for_timeout(800); a.click("nav button.play"); a.click("text=Expo, Coimbatore"); a.wait_for_selector("table.plain thead"); a.wait_for_timeout(400); check("the columns are remembered", "Remarks" in a.inner_text("table.plain thead"))
    a.evaluate("document.querySelector('main').scrollTo(0, 1500)"); a.wait_for_timeout(200); a.locator("table.plain tbody .link").nth(35).click(); a.wait_for_timeout(300); box = a.locator("aside[aria-label='One company'] h2").bounding_box(); check("a company far down the table opens in view", 50 < box["y"] < 140, box); snap("g-deep"); a.keyboard.press("Escape")
    a.evaluate("document.querySelector('main').scrollTo(0, 0)")
    for w, h in ((1024, 768), (390, 844), (360, 700)):
        a.set_viewport_size({"width": w, "height": h}); a.wait_for_timeout(300); snap(f"g{w}"); fits = lambda: a.evaluate("document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll('main *')].every(e => e.getBoundingClientRect().right <= innerWidth + 1)"); check(f"the list fits at {w}", fits()); a.click("text=Thistlewick Valves"); a.wait_for_timeout(300); snap(f"g{w}-open"); check(f"a company fits at {w}", fits()); a.click("aside[aria-label='One company'] button:has-text('Close')")
    a.evaluate("document.querySelector('main').scrollTo(0, 900)"); a.wait_for_timeout(200); a.locator("table.plain tbody .link").nth(14).click(); a.wait_for_timeout(300); up = a.evaluate("document.querySelector('main').scrollTop"); a.click("aside[aria-label='One company'] button:has-text('Close')"); a.wait_for_timeout(300); check("on a phone, closing goes back to the same place", up == 0 and a.evaluate("document.querySelector('main').scrollTop") > 700, up); a.evaluate("document.querySelector('main').scrollTo(0, 0)")
    a.click("text=‹ Playground"); a.wait_for_selector("text=of your 10 lists"); snap("g390-home"); check("your lists fit a phone", fits()); a.set_viewport_size({"width": 1366, "height": 900}); snap("g-home")
    a.set_input_files("input[aria-label='Any other list']", path); a.wait_for_selector("text=How the app reads it"); a.click("nav button.insights"); a.wait_for_timeout(400); check("leaving a half-matched list asks first", len(asked) == 1 and "Leave" in asked[0], asked); a.click("nav button.play")
    a.click("text=Delete"); a.wait_for_selector("text=No lists yet"); check("deleting asks, and says what goes", "notes" in asked[-1] and one("select count(*) from cbci.play_list")[0] == 0, asked); br.close()
clean_up(); print("ALL PASSED" if not bad else f"{len(bad)} FAILED: {bad}"); sys.exit(bool(bad))
