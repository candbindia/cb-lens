"""Import any list, part one: opening files, matching columns, reading values. Needs the app on http://localhost:8000 and a TEST database:
   DATABASE_URL=postgresql://... python tests/test_import.py"""
import datetime as dt, io, os, sys, tempfile, time
from pathlib import Path
import httpx, openpyxl, psycopg
from playwright.sync_api import sync_playwright
os.environ.setdefault("AUTH_MODE", "local")
if not any(h in os.environ.get("DATABASE_URL", "") for h in ("localhost", "127.0.0.1")): sys.exit("Only on a test database on this computer")
sys.path.insert(0, str(Path(__file__).parents[1] / "backend"))
B, bad = "http://localhost:8000", []
def check(name, ok, info=""):
    print("PASS" if ok else "FAIL", name, "" if ok else info); ok or bad.append(name)
db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def client(who):
    t = httpx.post(B + "/api/login", json={"email": f"{who}@cbci.test", "password": f"local-test-{who}"}).json()["token"]
    return httpx.Client(base_url=B + "/api", headers={"Authorization": "Bearer " + t}, timeout=90)
admin, member = client("admin"), client("member")
state = lambda: db.execute("select (select count(*) from cbci.company), (select max(version) from cbci.company), (select count(*) from cbci.history), (select count(*) from cbci.upload)").fetchone()
before = state()
def book(rows, title="List", **more):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = title
    for r in rows: ws.append(r)
    for n, rr in more.items():
        w = wb.create_sheet(n); w.sheet_state = "hidden" if n.startswith("hid") else "visible"
        for r in rr: w.append(r)
    b = io.BytesIO(); wb.save(b); return b.getvalue()
def send(blob, name="x.xlsx", who=admin): return who.post("/admin/import", params={"name": name}, content=blob)
def opened(blob, name="x.xlsx"):
    r = send(blob, name); assert r.status_code == 200, r.text; return r.json()
def goes(f): return {c["head"]: c["field"] for c in f["columns"]}
def result(f, year="", **change):
    m = [{"i": c["i"], "field": change.get(c["head"], {}).get("field", c["field"]), "unit": change.get(c["head"], {}).get("unit", c["unit"])} for c in f["columns"]]
    r = admin.post(f"/admin/import/{f['token']}/read", json={"match": m, "year": year}); assert r.status_code == 200, r.text; return r.json()
def one(kind, *cells, unit=None):
    """How each cell of one column is read."""
    head = {"money": "Revenue", "started": "Year started", "finyear": "Year of figures", "district": "District", "email": "Email", "cin": "CIN", "pin": "PIN code", "sectors": "Sector", "entity_type": "Entity type", "status": "Company status", "website": "Website", "employees": "Employees"}[kind]
    f = opened(book([["Company name", head]] + [[f"Firm {i}", c] for i, c in enumerate(cells)]))
    key = {"money": "revenue", "started": "inc", "finyear": "fin_date", "email": "emails"}.get(kind, kind)
    r = result(f, **{head: {"field": key, "unit": unit}}); assert not r["needs"], r["needs"]
    return [x.get(key) for x in r["preview"]]

# ---- layouts
f = opened(book([["Expo 2026"], [], ["S.No", "Firm", "CIN No", "Turnover FY25 (Rs. in Lakhs)", "Turnover FY24 (Rs. in Lakhs)", "Mail id", "Place", "Interested in"],
                 [1, "Sri Balaji Engg", "U29120TZ1996PTC006902", 1240, 1100, "info@example.com", "Kovai", "Funding"],
                 [2, "Vaigai Cold Chain", "u52100 tn2026ptc188210", "12.5 Cr", 900, "sales@vaigai.example", "Trichy", "IPO"],
                 [3, "Noyyal Filters", None, 300, None, "not given", "Salem", ""], [None, "Total", None, 1540]]))
g = goes(f)
check("a title above the headings is skipped", f["heading"] == 3 and f["rows"] == 4, (f["heading"], f["rows"]))
check("columns find their place", (g["Firm"], g["CIN No"], g["Mail id"], g["Place"]) == ("name", "cin", "emails", "district"), g)
check("the newest of two years is used, and says so", g["Turnover FY25 (Rs. in Lakhs)"] == "revenue" and not g["Turnover FY24 (Rs. in Lakhs)"] and "already goes" in f["columns"][4]["note"])
check("the year comes from the heading", f["year"] == "2025-03-31")
check("a place is only a suggestion", not next(c for c in f["columns"] if c["head"] == "Place")["sure"])
r = result(f, f["year"]); p = r["preview"]
check("lakhs in the column, crores in the cell", [x["revenue"] for x in p] == [124e6, 125e6, 30e6], [x["revenue"] for x in p])
check("a CIN with spaces and small letters is cleaned", p[1]["cin"] == "U52100TN2026PTC188210")
check("other spellings are understood and listed", [x["district"] for x in p] == ["Coimbatore", "Tiruchirappalli", "Salem"] and {x["to"] for x in r["read_as"]} == {"Coimbatore", "Tiruchirappalli"})
check("a total row is not a company", r["ready"] == 3 and r["unusable"]["rows"][0]["row"] == 7, r["unusable"])
check("what can't be read is listed with its row", r["problems"][0]["cells"] == [{"row": 6, "text": "not given"}], r["problems"])
check("the year goes with the figures", all(x["fin_date"] == "2025-03-31" for x in p))
f = opened("Company;Turnover;City\nAlpha;1,200;Erode\nBeta;900;Salem\n".encode("utf-16")); check("a CSV with semicolons, saved by Excel as Unicode", goes(f) == {"Company": "name", "Turnover": "revenue", "City": "city"}, goes(f))
r = result(f); check("no unit, no reading", "unit" in r["needs"][0] and "preview" not in r, r); check("until it is chosen", result(f, Turnover={"unit": 1e7})["preview"][0]["revenue"] == 1.2e10)
f = opened("Firm,Address\n\"Raja, Sons\",\"1, Main St\nErode\"\nCaf\u00e9,x\n".encode("cp1252")); check("commas and line breaks inside quotes, old Windows letters", result(f)["preview"][0]["name"] == "Raja, Sons" and result(f)["preview"][1]["name"] == "Café" and f["rows"] == 2)
f = opened(book([["U29120TZ1996PTC006902", "Alpha Engg", "a@b.example"], ["U52100TN2026PTC188210", "Beta", "c@d.example"]]))
check("a list without headings", f["heading"] == 0 and goes(f)["Column A"] == "cin" and goes(f)["Column C"] == "emails" and f["rows"] == 2, goes(f))
f = opened(book([["Notes"], ["read me"]], "Read me", Visitors=[["Firm", "City"], ["Alpha", "Erode"], ["Beta", "Karur"]], hidden=[["Firm"], ["Secret"]]))
check("the sheet with the list is picked, a hidden one isn't offered", f["sheet"] == "Visitors" and f["sheets"] == ["Read me", "Visitors"], f["sheets"])
r = admin.post(f"/admin/import/{f['token']}/look", json={"sheet": "Read me"}).json(); check("another sheet", r["sheet"] == "Read me" and goes(r))
r = admin.post(f"/admin/import/{f['token']}/look", json={"sheet": "Visitors", "heading": 0}).json(); check("another heading row", r["heading"] == 0 and r["rows"] == 3, r)
check("a sheet that isn't there", admin.post(f"/admin/import/{f['token']}/look", json={"sheet": "hidden"}).status_code == 400)
f = opened(book([["Firm", "Company name", "Name"], ["A", "Alpha", "Ravi"], ["B", "Beta", "Mani"]])); check("never two columns for one place", sorted(goes(f).values()) == ["", "", "name"], goes(f))
r = result(f, **{h: {"field": "name"} for h in ("Firm", "Company name")}); check("and choosing it twice is refused", "2 columns" in r["needs"][0], r)
r = result(f, **{h: {"field": ""} for h in ("Firm", "Company name", "Name")}); check("a name or a CIN is needed", "name or the CIN" in r["needs"][0], r)
f = opened(book([["Firm", "Contact person", "Mobile"], ["Alpha", "Ravi", 9840012345], ["Beta", "Mani", 9840012346]])); check("people and phones are not guessed", goes(f) == {"Firm": "name", "Contact person": "", "Mobile": ""}, goes(f))
f = opened(book([["Firm"], ["Kovai Gears (P) Ltd"], ["KOVAI GEARS PRIVATE LIMITED"], ["Other"]])); check("a company listed twice is found by its name", result(f)["twice"]["rows"] == [{"name": "Kovai Gears (P) Ltd", "rows": [2, 3]}], result(f)["twice"])

# ---- values
check("amounts", one("money", 5, "₹ 5", "1,234.5", "12 Cr", "3.5 lakhs", "Rs. 7 crores", "2 mn", "$5", "10-15 Cr", unit=1) == [5, 5, 1234.5, 12e7, 3.5e5, 7e7, 2e6, None, None], one("money", 5, "₹ 5", "1,234.5", "12 Cr", "3.5 lakhs", "Rs. 7 crores", "2 mn", "$5", "10-15 Cr", unit=1))
check("words and minus are not a revenue", one("money", "approx 5", "-4", "(4)", "NA", 0, "5CR", unit=1e5) == [None, None, None, None, 0, 5e7], one("money", "approx 5", "-4", "(4)", "NA", 0, "5CR", unit=1e5))
check("1,000 is a thousand rupees only when the unit is rupees", one("money", "1,000", "12,000", 3, unit=1e7) == [1e10, 12e10, 3e7], one("money", "1,000", "12,000", 3, unit=1e7))
check("cells that all say their unit need none chosen", one("money", "5 Cr", "50 lakh") == [5e7, 5e6])
check("years of figures", one("finyear", "FY26", "2024-25", "FY 2023-2024", 2025, "Mar 2024", dt.date(2025, 3, 31), "FY40", "soon", "2024-29") == ["2026-03-31", "2025-03-31", "2024-03-31", "2025-03-31", "2024-03-31", "2025-03-31", None, None, None],
      one("finyear", "FY26", "2024-25", "FY 2023-2024", 2025, "Mar 2024", dt.date(2025, 3, 31), "FY40", "soon", "2024-29"))
check("years started", one("started", 1996, "2004", dt.date(2010, 5, 6), "06/05/2011", 2099, "old") == ["1996-01-01", "2004-01-01", "2010-05-06", "2011-05-06", None, None])
check("districts, and places that only look like one", one("district", "coimbatore dt", "TUTICORIN", "Thiruvalur", "Tirupati", "Bengaluru", "Thiruvarur") == ["Coimbatore", "Thoothukudi", "Thiruvallur", None, None, "Thiruvarur"], one("district", "coimbatore dt", "TUTICORIN", "Thiruvalur", "Tirupati", "Bengaluru", "Thiruvarur"))
check("emails", one("email", "A@B.example; c@d.example", "x y@z.example", "nope") == ["a@b.example, c@d.example", "y@z.example", None])
check("CINs", one("cin", "L29120TZ1996PLC006902", "AAB-1234", "U29120TZ1996PTC00690", 12345) == ["L29120TZ1996PLC006902", "AAB-1234", None, None])
check("PIN codes typed as numbers", one("pin", 641001, "641 002", 64100) == ["641001", "641002", None]); check("company types", one("entity_type", "Pvt Ltd", "llp", "Proprietor") == ["Private Limited Company", "Limited Liability Partnership", None])
check("sectors must be the app's own", one("sectors", "auto, retail", "Textiles", "Auto; Textiles") == [["Auto", "Retail"], None, ["Auto"]], one("sectors", "auto, retail", "Textiles", "Auto; Textiles")); check("web addresses", one("website", "www.a.example", "me@a.example", "yes") == ["www.a.example", None, None])

# ---- team columns
db.execute("insert into cbci.custom_column(key,label,type,options) values('t_lead','Lead stage','dropdown','[\"Hot\",\"Cold\"]'),('t_met','Met on','date','[]')")
f = opened(book([["Firm", "Lead Stage", "Met on", "Remarks"], ["Alpha", "hot", "01/12/2026", "x"], ["Beta", "Warm", dt.date(2026, 12, 2), "y"]])); r = result(f)
check("team columns match by name and follow their own rules", [(x.get("custom.t_lead"), x.get("custom.t_met")) for x in r["preview"]] == [("Hot", "2026-12-01"), (None, "2026-12-02")] and "listed options" in r["problems"][0]["why"], r)
db.execute("delete from cbci.custom_column where key in ('t_lead','t_met')")

# ---- files that aren't lists, and who may do this
for name, blob, word in (("empty", b"", "empty"), ("old xls", b"\xd0\xcf\x11\xe0" + b"0" * 900, ".xls"), ("a picture", b"\x89PNG\r\n\x1a\n\x00\x00\x00", "not an Excel"), ("a broken zip", b"PK\x03\x04junk", "not an Excel"), ("headings only", book([["Firm", "City"]]), "no rows"), ("an empty sheet", book([]), "no rows")):
    r = send(blob); check(f"{name}: says what is wrong", r.status_code == 400 and word in r.json()["detail"], r.text)
import load
r = send(book([[h for _, h, _ in load.FIELDS], ["x"] * 28])); check("the master file is sent to the right box", r.status_code == 400 and "Master database" in r.json()["detail"], r.text)
r = send(book([["Firm"]] + [[f"F{i}"] for i in range(20_100)])); check("too many rows", r.status_code == 400 and "20,000" in r.json()["detail"], r.text); check("too big", send(b"a" * (20 * 1024 * 1024 + 1)).status_code == 413)
check("members can read a list too, for their Playground", send(book([["Firm"], ["A"]]), who=member).status_code == 200 and member.get("/admin/import/template").status_code == 200)
f = opened(book([["Firm"], ["A"]])); check("a wrong ticket opens nothing", admin.post("/admin/import/zzz/read", json={"match": []}).status_code == 410)
admin.delete(f"/admin/import/{f['token']}"); check("a closed file is gone", admin.post(f"/admin/import/{f['token']}/read", json={"match": []}).status_code == 410)
t = openpyxl.load_workbook(io.BytesIO(admin.get("/admin/import/template").content)); ws = t.active; ws.append(["Alpha", "U29120TZ1996PTC006902", "Erode", "Erode", "a@b.example", "a.example", "Auto", 12, 1, 2, "FY26", 50]); b_ = io.BytesIO(); t.save(b_)
f = opened(b_.getvalue()); check("every column of our own template is certain", all(c["sure"] and (not c["field"] in ("revenue", "profit", "ebitda") or c["unit"] == 1e7) for c in f["columns"]), [(c["head"], c["field"], c["sure"], c["unit"]) for c in f["columns"]])
big = book([["Company name", "CIN", "Turnover (Cr)", "District", "Email", "City"]] + [[f"Firm {i} Private Limited", f"U29120TZ2010PTC{i:06}", i % 900, "Kovai", f"a{i}@b.example", "Erode"] for i in range(20_000)])
s = time.time(); f = opened(big); a = time.time() - s; s = time.time(); r = result(f); check("20,000 rows are quick", a < 12 and time.time() - s < 4 and r["ready"] == 20_000, (a, time.time() - s)); print("     open %.1f s, read %.1f s" % (a, time.time() - s))
admin.delete(f"/admin/import/{f['token']}")

# ---- the screen
shots = os.environ.get("SHOTS")
d = tempfile.mkdtemp(); path = f"{d}/Expo visitors.xlsx"
Path(path).write_bytes(book([["Coimbatore Expo 2026"], ["Firm", "CIN No", "Turnover FY25", "Mail id", "Place", "Stall no"], ["Sri Balaji Engg", "U29120TZ1996PTC006902", 12.4, "info@example.com", "Kovai", "B-114"], ["Vaigai Cold Chain", "U52100TN2026PTC18821", 9, "sales@vaigai.example", "Trichy", "B-2"],
                             ["Noyyal Filters", None, "30 lakh", "none", "Salem", "B-3"], ["Palar Leathers", None, 4, None, "Kovai", "C-1"], ["Noyyal Filters", None, 5, None, "Salem", "C-9"]], "Visitors", Other=[["Firm"], ["Zed"]]))
with sync_playwright() as p:
    a = p.chromium.launch().new_page(viewport={"width": 1366, "height": 900}); a.on("pageerror", lambda e: check("no errors on the page", False, e)); a.goto(B)
    a.fill("input[type=email]", "admin@cbci.test"); a.fill("input[type=password]", "local-test-admin"); a.keyboard.press("Enter"); a.wait_for_selector(".count", timeout=60000)
    a.click("nav button.admin"); a.wait_for_selector("text=Any other list"); snap = lambda n: shots and a.screenshot(path=f"{shots}/{n}.png", full_page=False); snap("start")
    a.set_input_files("input[aria-label='Any other list']", path); a.wait_for_selector("h1:has-text('Match columns')"); a.wait_for_selector(".note.hot")
    check("it waits for the unit", "Choose the unit for “Turnover FY25”" in a.inner_text(".note.hot") and not a.locator("text=How the app reads it").count()); snap("unit")
    a.get_by_label("Unit for Turnover FY25").select_option(label="₹ crore"); a.wait_for_selector("text=How the app reads it"); t = a.inner_text(".admin .page")
    check("then shows how it is read", "₹12.4 Cr" in t and "Middle value ₹5 Cr" in t and "FY25" in t, t[:900]); check("and what to look at", "has 20 characters" in t and "listed twice" in t and "Other spellings" in t)
    a.locator("summary", has_text="Other spellings").click(); check("spellings are shown", "Kovai (2) → Coimbatore" in a.inner_text(".look"), a.inner_text(".look")); snap("read"); a.locator(".look").scroll_into_view_if_needed(); a.evaluate("document.querySelector('main').scrollTo(0,99999)"); snap("read2")
    a.get_by_label("Stall no goes to").select_option("name"); a.wait_for_selector("text=Used twice"); check("two for one place stops it", "2 columns go to Company name" in a.inner_text(".note.hot")); a.get_by_label("Stall no goes to").select_option(""); a.wait_for_selector("text=How the app reads it")
    a.click("button:has-text('Next rows')"); check("more rows", "Row 6" in a.inner_text(".read"), a.inner_text(".read")[:200])
    a.click(".admin nav button:has-text('People')"); a.wait_for_selector("#a-people"); a.click(".admin nav button:has-text('Upload data')"); check("looking elsewhere keeps the file", a.locator("h1:has-text('Match columns')").is_visible())
    for w, h in ((1024, 768), (390, 844)):
        a.set_viewport_size({"width": w, "height": h}); a.wait_for_timeout(300); a.evaluate("document.querySelector('main').scrollTo(0,0)"); snap(f"w{w}"); a.evaluate("document.querySelector('main').scrollTo(0,99999)"); snap(f"w{w}b")
        check(f"nothing sticks out at {w}", a.evaluate("document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll('.admin .page *')].every(e => e.getBoundingClientRect().right <= innerWidth + 1)"))
    a.set_viewport_size({"width": 1366, "height": 900}); a.get_by_label("Sheet").select_option("Other"); a.wait_for_timeout(1200); check("another sheet on the screen", "Zed" in a.inner_text(".read"))
    a.click("button:has-text('Close this file')"); check("closing goes back", a.locator("text=Earlier uploads").is_visible() and a.locator("text=Any other list").is_visible())
    with a.expect_download() as dl: a.click("text=Download a blank template")
    check("the template downloads", dl.value.suggested_filename == "company-list-template.xlsx")
    a.set_input_files("input[aria-label='Any other list']", {"name": "x.png", "mimeType": "image/png", "buffer": b"\x89PNG\x00\x00"}); a.wait_for_selector(".note.bad"); check("a wrong file says so", "not an Excel" in a.inner_text(".note.bad"))
check("nothing in the database changed", state() == before, (before, state()))
print("ALL PASSED" if not bad else f"{len(bad)} FAILED: {bad}"); sys.exit(bool(bad))
