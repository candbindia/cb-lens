"""Import any list, part three: what is saved, what stays, and undo. Needs the app on http://localhost:8000 and a TEST database:
   DATABASE_URL=postgresql://... python tests/test_saving.py"""
import datetime as dt, io, os, sys, tempfile, threading, time
from pathlib import Path
import httpx, openpyxl, psycopg
from psycopg.types.json import Jsonb
from playwright.sync_api import sync_playwright
os.environ.setdefault("AUTH_MODE", "local")
if not any(h in os.environ.get("DATABASE_URL", "") for h in ("localhost", "127.0.0.1")): sys.exit("Only on a test database on this computer")
B, bad = "http://localhost:8000", []
def check(name, ok, info=""):
    print("PASS" if ok else "FAIL", name, "" if ok else info); ok or bad.append(name)
db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
one = lambda q, *a: db.execute(q, a).fetchone()
def client(who):
    t = httpx.post(B + "/api/login", json={"email": f"{who}@cbci.test", "password": f"local-test-{who}"}).json()["token"]
    return httpx.Client(base_url=B + "/api", headers={"Authorization": "Bearer " + t}, timeout=120)
admin, member = client("admin"), client("member")
NEWC = ("U28999TZ2019PTC931245", "L28999TN2001PLC931246", "ZZZ-9311")
def clean_up():
    db.execute("delete from cbci.conflict where company_id in (select id from cbci.company where cin like 'U99999T_2020PTC98%%' or cin = any(%s))", (list(NEWC),))
    db.execute("delete from cbci.history where company_id in (select id from cbci.company where cin like 'U99999T_2020PTC98%%' or cin = any(%s))", (list(NEWC),))
    db.execute("delete from cbci.company where cin like 'U99999T_2020PTC98%%' or cin = any(%s)", (list(NEWC),)); db.execute("delete from cbci.custom_column where key in ('t_lead','t_note')"); db.execute("delete from cbci.import_match")
    db.execute("delete from cbci.upload where kind='list'"); db.execute("delete from cbci.undo_row where upload_id not in (select id from cbci.upload)")
clean_up()
kept_uploads, kept_undo = one("select coalesce(max(id),0) from cbci.upload")[0], one("select count(*) from cbci.undo_row")[0]
db.execute("insert into cbci.custom_column(key,label,type) values('t_lead','Lead from','text'),('t_note','Met by','text')")
N = lambda i: f"U99999TZ2020PTC98000{i}"
def make(i, name, **f):
    f = {"district": "Coimbatore", "status": "Active", **f}; cols = ",".join(f)
    return one(f"insert into cbci.company(cin,name,{cols}) values(%s,%s,{','.join(['%s'] * len(f))}) returning id", N(i), name, *[Jsonb(v) if isinstance(v, dict) else v for v in f.values()])[0]
Y = lambda y: dt.date(y, 3, 31)
blank = make(1, "MARLOWE CASTINGS PRIVATE LIMITED"); full = make(2, "BRINDLE VALVES PRIVATE LIMITED", revenue=124_012_345, profit=10_000_000, ebitda=20_000_000, fin_date=Y(2025), emails="old@brindle.example", city="Erode", inc=dt.date(2020, 5, 6), website="https://www.brindle.example/")
team = make(3, "CORVANE FOODS PRIVATE LIMITED", city="Team City", emails="team@corvane.example", overrides=["city", "emails"], custom={"t_lead": "Typed by us"}); newer = make(4, "DAPPLE MOTORS PRIVATE LIMITED", revenue=5e8, profit=1e7, fin_date=Y(2026))
half = make(5, "ELDERWICK MILLS PRIVATE LIMITED", revenue=1e8, profit=5e6, ebitda=9e6, fin_date=Y(2024)); mine = make(6, "FENWICK PUMPS PRIVATE LIMITED", revenue=1e8, fin_date=Y(2025), overrides=["revenue", "profit", "ebitda", "fin_date"]); undated = make(7, "GOSSAMER YARN PRIVATE LIMITED", revenue=1e8)
snap = lambda: db.execute("select id, to_jsonb(k) - 'version' - 'updated_at' from cbci.company k order by id").fetchall()
clash = lambda: db.execute("select company_id, field, team_value, file_value from cbci.conflict order by 1,2").fetchall()
before, before_clash, dataset = snap(), clash(), one("select value from cbci.setting where key='dataset_id'")[0]
made = {}
def book(rows):
    if repr(rows) in made: return made[repr(rows)]   # the same file again, byte for byte
    wb = openpyxl.Workbook(); ws = wb.active
    for r in rows: ws.append(r)
    b = io.BytesIO(); wb.save(b); made[repr(rows)] = b.getvalue(); return b.getvalue()
HEAD = ["Company name", "CIN", "District", "City", "Email", "Website", "Revenue (₹ Cr)", "Net profit (₹ Cr)", "EBITDA (₹ Cr)", "Year of figures", "Lead from", "Year started"]
def start(rows, head=HEAD, year="", settle=None, name="Expo.xlsx"):
    f = admin.post("/admin/import", params={"name": name}, content=book([head] + rows)).json(); assert "token" in f, f
    r = admin.post(f"/admin/import/{f['token']}/read", json={"match": f["columns"], "year": year}).json(); assert not r["needs"], r
    r = admin.post(f"/admin/import/{f['token']}/find", json={"choices": settle or {}}); assert r.status_code == 200, r.text
    return f["token"]
def look(t, mode="fill"): r = admin.post(f"/admin/import/{t}/preview", json={"mode": mode}); assert r.status_code == 200, r.text; return r.json()
def save(t, mode="fill", mark=None, code=200): r = admin.post(f"/admin/import/{t}/save", json={"mode": mode, "mark": mark or look(t, mode)["mark"]}); check(f"save answers {code}", r.status_code == code, r.text[:300]); return r.json()
def row(i): return one("select to_jsonb(k) from cbci.company k where id=%s", i)[0]
lines = lambda p, k: {(x["id"], x["field"]): x for x in p["lists"][k]}
undo_last = lambda: admin.post(f"/admin/uploads/{one('select max(id) from cbci.upload')[0]}/undo")
LIST = [["Marlowe", N(1), None, "Avinashi", "hi@marlowe.example", "marlowe.example", 12, 1, 2, "FY25", "Expo", 2019],
        ["Brindle", N(2), "Salem", None, "new@brindle.example", "brindle.example", 12.4, 3, None, "FY25", "Expo", 2020],
        ["Corvane", N(3), None, "List City", "team@corvane.example", None, None, None, None, None, "Expo", None],
        ["Dapple", N(4), None, None, None, None, 99, 9, None, "FY25", None, None],
        ["Elderwick", N(5), None, None, None, None, 20, None, None, "FY25", None, None],
        ["Fenwick", N(6), None, None, None, None, 30, 3, 4, "FY26", None, None],
        ["Gossamer", N(7), None, None, None, None, 11, None, None, None, None, None],
        ["Halcyon New Pvt Ltd", NEWC[0], "Erode", "Bhavani", "a@halcyon.example", None, 7, None, None, "FY25", "Expo", None], ["Ironquay Limited", NEWC[1], None, None, None, None, None, None, None, None, None, None], ["Jasperine LLP", NEWC[2], None, None, None, None, None, None, None, None, None, None],
        [None, "U28999TZ2019PTC931299", "Erode", None, None, None, None, None, None, None, None, None], ["Nobodyx Knowsq", None, None, None, None, None, None, None, None, None, None, None], ["Keralax", "U15400KL2019PTC055555", None, None, None, None, None, None, None, None, None, None], ["Total", None, None, None, None, None, 900, None, None, None, None, None]]

# ---- keep ours: only blanks
t = start(LIST); p = look(t); fill, kept = lines(p, "filled"), lines(p, "kept")
check("nothing is saved by looking", snap() == before and clash() == before_clash)
check("blanks are filled", {f for i, f in fill if i == blank} == {"city", "emails", "website", "revenue", "profit", "ebitda", "fin_date", "custom.t_lead", "inc"}, [k for k in fill if k[0] == blank])
check("what we have is not", not p["counts"]["changed"] and not p["counts"]["clash"] and kept[(full, "district")]["why"] == "We have a different value", p["counts"])
check("₹12.4 Cr is our ₹12,40,12,345, and 2020 our 6 May 2020", (full, "revenue") not in kept and (full, "inc") not in kept and (full, "website") not in kept, [k for k in kept if k[0] == full])
check("a team column that is blank is filled", (full, "custom.t_lead") in fill); check("what the team typed stays", kept[(team, "city")]["why"] == "Your team set this" and (team, "emails") not in kept)
check("older figures stay out", "Ours are newer: FY26" in kept[(newer, "revenue")]["why"] and (newer, "profit") in kept and not any(i == newer for i, _ in fill), kept.get((newer, "revenue")))
check("a part of a newer year stays out", "no net profit or EBITDA" in kept[(half, "revenue")]["why"], kept.get((half, "revenue"))); check("figures without a year stay out", "doesn't say which year" in kept[(undated, "revenue")]["why"], kept.get((undated, "revenue")))
check("new ones", [x["cin"] for x in p["lists"]["insert"]] == list(NEWC), p["lists"]["insert"])
why = {x["row"]: x["why"] for x in p["lists"]["out"]}; check("each row left out has its reason", "no name" in why[12] and "no CIN" in why[13] and "another state" in why[14] and "total" in why[15], why)
r = admin.post(f"/admin/import/{t}/leftout", json={}); ws = openpyxl.load_workbook(io.BytesIO(r.content)).active; got = list(ws.values); check("they can be downloaded as they were", got[0][:3] == ("Row", "Why it was not saved", "Company name") and got[2][2] == "Nobodyx Knowsq" and len(got) == 5, got)
check("members can't", member.post(f"/admin/import/{t}/preview", json={}).status_code == 403 and member.post(f"/admin/import/{t}/save", json={"mode": "fill"}).status_code == 403)
s = save(t, mark="old", code=409); check("only what was shown is saved", "changed while you were looking" in s["detail"] and snap() == before)
since = one("select max(version) from cbci.company")[0]; s = save(t); a = row(blank)
check("it says what it did", "3 companies added" in s["said"] and "filled in" in s["said"], s); check("saved", a["city"] == "Avinashi" and a["revenue"] == 12e7 and a["fin_date"] == "2025-03-31" and a["custom"] == {"t_lead": "Expo"} and a["overrides"] == [] and a["name"] == "MARLOWE CASTINGS PRIVATE LIMITED", a)
h = one("select to_jsonb(k) from cbci.company k where cin=%s", NEWC[0])[0]; check("a new company", h["source"] == "list" and h["inc"] == "2019-01-01" and h["entity_type"] == "Private Limited Company" and h["status"] == "Not known" and h["listed"] == "No" and h["revenue"] == 7e7, h)
check("listed and LLP from the CIN", one("select listed, entity_type from cbci.company where cin=%s", NEWC[1]) == ("Yes", "Public Limited Company") and one("select entity_type from cbci.company where cin=%s", NEWC[2])[0] == "Limited Liability Partnership")
ch = admin.get("/changes", params={"since": since, "dataset": dataset}).json(); check("open screens fetch only these rows", not ch.get("reset") and len(ch["rows"]) == p["updated"] + 3, (ch.get("reset"), len(ch.get("rows", []))))
check("the file is closed after saving", admin.post(f"/admin/import/{t}/preview", json={}).status_code == 410); up = admin.get("/admin/uploads").json()[0]; check("it is listed, and can be undone", up["kind"] == "list" and up["can_undo"] and up["summary"]["said"] == s["said"], up)
t = start(LIST); p = look(t); check("the same list again changes nothing", p["counts"]["filled"] == p["counts"]["insert"] == 0 and p["seen"]["who"] == "admin@cbci.test", p["counts"]); check("and isn't saved", admin.post(f"/admin/import/{t}/save", json={"mode": "fill", "mark": p["mark"]}).status_code == 400)
r = undo_last(); check("undo puts everything back exactly", r.status_code == 200 and snap() == before and clash() == before_clash, (r.text[:200], [x for x, y in zip(snap(), before) if x != y][:1])); check("once only", undo_last().status_code == 409)

# ---- use the list's
t = start(LIST); p = look(t, "replace"); c, k, d = lines(p, "changed"), lines(p, "kept"), lines(p, "clash")
check("different values are replaced, old and new shown", c[(full, "district")]["now"] == "Coimbatore" and c[(full, "district")]["after"] == "Salem" and c[(full, "profit")]["after"] == 3e7, c)
check("an email is added, ours isn't lost", c[(full, "emails")]["after"] == "old@brindle.example, new@brindle.example", c.get((full, "emails"))); check("a blank in the list erases nothing", (full, "city") not in c and (full, "ebitda") not in c)
check("team values go to Differences, theirs and a team column's", {x for x in d if x[0] == team} == {(team, "city"), (team, "custom.t_lead")}, list(d)); check("figures the team holds go together", {f for i, f in d if i == mine} == {"revenue", "profit", "ebitda", "fin_date"}, list(d))
check("older, partial and undated figures still stay out", all((i, "revenue") in k for i in (newer, half, undated)), list(k))
save(t, "replace"); f_ = row(full); check("saved", f_["district"] == "Salem" and f_["revenue"] == 124_012_345 and f_["profit"] == 3e7 and f_["ebitda"] == 2e7, f_); check("the team's value stays", row(team)["city"] == "Team City" and row(mine)["revenue"] == 1e8)
q = {(x["company_id"], x["field"]): x for x in admin.get("/admin").json()["conflicts"]}; check("Differences shows them", q[(team, "custom.t_lead")]["file_value"] == "Expo" and q[(team, "city")]["file_value"] == "List City")
admin.post(f"/admin/conflicts/{q[(team, 'custom.t_lead')]['id']}", json={"use": "file"}); check("a team column can take the list's value", row(team)["custom"]["t_lead"] == "Expo")
hid = one("select max(id) from cbci.history where company_id=%s", team)[0]; admin.post(f"/history/{hid}/undo"); check("and be undone from its history", row(team)["custom"]["t_lead"] == "Typed by us")
db.execute("delete from cbci.history where company_id=%s", (team,))
r = undo_last(); check("undo again, exactly", snap() == before and clash() == before_clash, [(x, y) for x, y in zip(snap(), before) if x != y][:1])

# ---- the team keeps working after an import
t = start(LIST); save(t); v = row(blank)["version"]; admin.patch(f"/companies/{blank}", json={"version": v, "changes": {"city": "Fixed by us", "custom.t_note": "Ravi"}}); hc = one("select id from cbci.company where cin=%s", NEWC[0])[0]; admin.patch(f"/companies/{hc}", json={"version": row(hc)["version"], "changes": {"city": "Ours now"}})
r = undo_last().json(); b_ = row(blank); check("undo leaves what the team typed since", b_["city"] == "Fixed by us" and b_["custom"] == {"t_note": "Ravi"} and b_["revenue"] is None and r["kept_rows"] == ["Halcyon New Pvt Ltd"], (b_["custom"], r))
check("the other new ones are gone", one("select count(*) from cbci.company where cin = any(%s)", list(NEWC))[0] == 1); r = admin.delete(f"/companies/{hc}"); check("an Admin can remove one that came with a list", r.status_code == 200, r.text)
db.execute("delete from cbci.removed where company_id=%s", (hc,)); db.execute("delete from cbci.history where company_id = any(%s)", ([blank, hc],)); db.execute("update cbci.company set city=null, custom='{}', overrides='{}' where id=%s", (blank,)); check("(put back)", snap() == before)

# ---- someone else is quicker
t = start(LIST); m = look(t)["mark"]; admin.patch(f"/companies/{full}", json={"version": row(full)["version"], "changes": {"pin": "600001"}}); r = save(t, mark=m, code=409); check("a colleague's change in between is noticed", "changed while" in r["detail"]); p = look(t); check("and the next look has it", p["mark"] != m)
db.execute("insert into cbci.company(cin,name) values(%s,'Quick One')", (NEWC[0],)); r = admin.post(f"/admin/import/{t}/preview", json={}); check("a CIN taken in between", r.status_code == 409 and "Quick One" in r.json()["detail"], r.text); db.execute("delete from cbci.company where cin=%s", (NEWC[0],))
db.execute("update cbci.company set pin=null, overrides='{}' where id=%s", (full,)); db.execute("delete from cbci.history where company_id=%s", (full,))
t = start(LIST); m = look(t)["mark"]; got = []; ts = [threading.Thread(target=lambda: got.append(admin.post(f"/admin/import/{t}/save", json={"mode": "fill", "mark": m}).status_code)) for _ in range(4)]; [x.start() for x in ts]; [x.join() for x in ts]
check("pressing Save four times saves once", sorted(got).count(200) == 1 and one("select count(*) from cbci.company where cin=%s", NEWC[0])[0] == 1, got); undo_last(); check("(put back again)", snap() == before)

# ---- units, unsettled rows, and the memory of a match
t = start([["Marlowe", N(1), 5], ["Brindle", N(2), 1240]], ["Company name", "CIN", "Revenue (₹ Cr)"], "2025-03-31"); p = look(t, "replace"); check("a hundredfold difference is pointed out", p["jumps"]["count"] == 1 and p["jumps"]["first"]["id"] == full, p["jumps"])
t = start([["Marlow Castingz", None, "x"], ["Brindle", N(2), "y"]], ["Company name", "CIN", "Met by"]); p = look(t); check("a row nobody settled is left out", p["counts"]["filled"] == 1 and "Not settled" in p["lists"]["out"][0]["why"], p["lists"])
db.execute("delete from cbci.import_match"); H2 = ["Party", "Volume", "Remarks here"]
f = admin.post("/admin/import", params={"name": "a.xlsx"}, content=book([H2, ["BRINDLE VALVES PRIVATE LIMITED", 3, "ab"], ["MARLOWE CASTINGS PRIVATE LIMITED", 4, "cd"]])).json(); check("nothing is remembered yet", f["last"] is None and not f["columns"][1]["field"], f["columns"])
m = [{"i": 0, "field": "name"}, {"i": 1, "field": "cap", "unit": 1e5}, {"i": 2, "field": "custom.t_note"}]; admin.post(f"/admin/import/{f['token']}/read", json={"match": m}); admin.post(f"/admin/import/{f['token']}/find", json={}); save(f["token"])
check("lakhs were used", row(full)["cap"] == 3e5); f = admin.post("/admin/import", params={"name": "b.xlsx"}, content=book([["Remarks here", "Party", "Volume"], ["z", "Other Co", 9]])).json(); g = {c["head"]: (c["field"], c["unit"]) for c in f["columns"]}
check("the next list with these columns starts the same way, in any order", f["last"]["who"] == "admin@cbci.test" and g == {"Party": ("name", None), "Volume": ("cap", 1e5), "Remarks here": ("custom.t_note", None)}, g); undo_last(); check("(put back once more)", snap() == before)

# ---- a long list
real = db.execute("select name, cin, id from cbci.company where status='Active' and cin not like 'U99999%' and city is null order by md5(name) limit 3000").fetchall() or db.execute("select name, cin, id from cbci.company where status='Active' and cin not like 'U99999%' and custom='{}' order by md5(name) limit 3000").fetchall()
t = start([[n, c, "Expo hall"] for n, c, _ in real], ["Company name", "CIN", "Met by"]); s = time.time(); p = look(t); a = time.time() - s; s = time.time(); save(t, mark=p["mark"]); b2 = time.time() - s; s = time.time(); undo_last(); c2 = time.time() - s
check("3,000 companies: quick, and undone exactly", p["counts"]["filled"] == len(real) and max(a, b2, c2) < 10 and snap() == before, (p["counts"], a, b2, c2)); print("     look %.1f s, save %.1f s, undo %.1f s" % (a, b2, c2))

# ---- the screen
shots = os.environ.get("SHOTS"); path = tempfile.mkdtemp() + "/Expo visitors.xlsx"; Path(path).write_bytes(book([HEAD] + LIST))
with sync_playwright() as p:
    br = p.chromium.launch(); pages = []
    for who in ("admin", "member"):
        a = br.new_context(viewport={"width": 1366, "height": 900}).new_page(); a.on("pageerror", lambda e: check("no errors on the page", False, e)); a.on("dialog", lambda d: d.accept()); a.goto(B)
        a.fill("input[type=email]", f"{who}@cbci.test"); a.fill("input[type=password]", f"local-test-{who}"); a.keyboard.press("Enter"); a.wait_for_selector(".count", timeout=60000); pages.append(a)
    a, m = pages; a.wait_for_timeout(600); snapit = lambda n: shots and (a.wait_for_timeout(300), a.screenshot(path=f"{shots}/{n}.png"))
    a.click("nav button.admin"); a.set_input_files("input[aria-label='Any other list']", path); a.wait_for_selector("text=How the app reads it"); a.click("button:has-text('Next: find the companies')"); a.wait_for_selector(".tabs"); a.click("button:has-text('Next: where it goes')"); a.wait_for_selector("text=Stay out"); snapit("s-where"); a.click("button:has-text('Next: check and save')"); a.wait_for_selector("text=Keep ours"); snapit("s-fill")
    a.locator("label", has_text="Use the list’s").click(); a.wait_for_selector(".tabs button:has-text('Changed')"); a.click(".tabs button:has-text('Changed')"); check("old and new are side by side", "Coimbatore" in a.inner_text("table.changed") and "Salem" in a.inner_text("table.changed")); snapit("s-changed"); a.click(".tabs button:has-text('Kept')"); snapit("s-kept")
    for wd, h in ((1024, 768), (390, 844)):
        a.set_viewport_size({"width": wd, "height": h}); snapit(f"s{wd}"); check(f"nothing sticks out at {wd}", a.evaluate("document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll('.admin .page *')].every(e => e.getBoundingClientRect().right <= innerWidth + 1)"))
    a.set_viewport_size({"width": 1366, "height": 900})
    with a.expect_download() as dl: (a.click(".tabs button:has-text('Not saved')"), a.click("button:has-text('Download these rows')"))
    check("rows not saved download", dl.value.suggested_filename == "rows-not-saved.xlsx"); a.click("button:has-text('Save this list')"); a.wait_for_selector("text=Earlier uploads"); a.wait_for_timeout(900); check("saved, and back at the uploads", "Saved:" in a.inner_text(".toast") and "3 companies added" in a.inner_text(".past"), a.inner_text(".past")[:300]); snapit("s-after")
    m.wait_for_timeout(5500); m.fill("header input", NEWC[0]); m.wait_for_timeout(600); check("a colleague sees the new company without reloading", "Halcyon" in m.inner_text(".body"), m.inner_text(".body")[:200]); m.locator(".body button.name").first.click(); m.wait_for_selector(".figs"); check("and where it came from", "Added from a list" in m.inner_text("header:has(h1)"), m.inner_text(".page")[:200])
    a.click(".admin nav button:has-text('Differences')"); a.wait_for_selector(".diff"); check("a team column has its name under Differences", "Lead from" in a.inner_text("#a-differences")); a.click(".admin nav button:has-text('Upload data')"); a.click("button:has-text('Undo last upload')"); a.wait_for_selector("text=Undone:"); a.wait_for_timeout(500); check("undone from the screen", snap() == before)
    m.keyboard.press("Escape"); m.wait_for_timeout(6500); check("and it leaves the colleague's list", "Halcyon" not in m.inner_text("main"), m.inner_text("main")[:200]); br.close()
check("everything is as it was", snap() == before and clash() == before_clash)
db.execute("delete from cbci.upload where id>%s", (kept_uploads,)); clean_up()
print("ALL PASSED" if not bad else f"{len(bad)} FAILED: {bad}"); sys.exit(bool(bad))
