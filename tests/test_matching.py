"""Import any list, part two: which companies we already have. Needs the app on http://localhost:8000 and a TEST database:
   DATABASE_URL=postgresql://... python tests/test_matching.py"""
import io, os, sys, tempfile, time
from pathlib import Path
import httpx, openpyxl, psycopg
from playwright.sync_api import sync_playwright
os.environ.setdefault("AUTH_MODE", "local")
if not any(h in os.environ.get("DATABASE_URL", "") for h in ("localhost", "127.0.0.1")): sys.exit("Only on a test database on this computer")
B, bad = "http://localhost:8000", []
def check(name, ok, info=""):
    print("PASS" if ok else "FAIL", name, "" if ok else info); ok or bad.append(name)
db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def client(who):
    t = httpx.post(B + "/api/login", json={"email": f"{who}@cbci.test", "password": f"local-test-{who}"}).json()["token"]
    return httpx.Client(base_url=B + "/api", headers={"Authorization": "Bearer " + t}, timeout=90)
admin, member = client("admin"), client("member")
state = lambda: db.execute("select (select count(*) from cbci.company), (select max(version) from cbci.company), (select count(*) from cbci.history), (select count(*) from cbci.upload)").fetchone()
def clean_up(): db.execute("with g as (delete from cbci.company where cin like 'U99999T_2020PTC99%' returning id) insert into cbci.removed select id, nextval('cbci.change_seq') from g")
clean_up()
MADE = [("U99999TZ2020PTC990001", "ZORVEX ENGINEERING WORKS PRIVATE LIMITED", "Coimbatore"), ("U99999TZ2020PTC990002", "SRI ZORVEX ENGINEERS PRIVATE LIMITED", "Salem"), ("U99999TN2020PTC990003", "QUILLBRIDGE FOODS LIMITED", "Chennai"),
        ("U99999TN2020PTC990004", "TWINLEAF AGRO PRIVATE LIMITED", "Erode"), ("U99999TN2020PTC990005", "TWINLEAF AGRO PRIVATE LIMITED", "Karur"), ("U99999TN2020PTC990006", "K Z Q PUMPS AND MOTORS PRIVATE LIMITED", "Tiruppur"), ("U99999TN2020PTC990007", "PLIMSOLDE TEXTILES LLP", None)]
ids = {c: db.execute("insert into cbci.company(cin,name,district,status,version) values(%s,%s,%s,'Active',nextval('cbci.change_seq')) returning id", (c, n, d)).fetchone()[0] for c, n, d in MADE}
A, S, Q, T1, T2, K, P_ = ids.values()
before = state()
def book(rows):
    wb = openpyxl.Workbook(); ws = wb.active
    for r in rows: ws.append(r)
    b = io.BytesIO(); wb.save(b); return b.getvalue()
HEAD = ["Company name", "CIN", "District", "Revenue (₹ Cr)"]
def start(rows, head=HEAD):
    f = admin.post("/admin/import", params={"name": "x.xlsx"}, content=book([head] + rows)).json()
    r = admin.post(f"/admin/import/{f['token']}/read", json={"match": f["columns"], "year": "2025-03-31"}).json(); assert not r["needs"], r
    return f["token"]
def find(t, who=admin, code=200, **body):
    r = who.post(f"/admin/import/{t}/find", json=body); assert r.status_code == code, (r.status_code, r.text[:300]); return r.json()
def where(t):
    """row -> (group, our company)"""
    out, c = {}, find(t)["counts"]
    for g, n in c.items():
        for s in range(0, n, 25):
            for e in find(t, group=g, start=s)["entries"]:
                for row in e.get("rows") or [e["rec"]["row"]]:
                    out[row if isinstance(row, int) else row["row"]] = (g, (e.get("company") or {}).get("id"), e)
    return out

LIST = [["Anything Zorvex Engineering", MADE[0][0], None, None],              # 2 the CIN decides
           ["Totally Different Traders", MADE[2][0], None, 1],                   # 3 the CIN is ours, the name isn't
           ["Quillbridge Foods Limited", None, "Chennai", 2],                    # 4 same name
           ["QUILLBRIDGE FOODS LTD", None, "Madurai", 2],                        # 5 same name, other district
           ["Twinleaf Agro Pvt Ltd", None, None, 2],                             # 6 two companies have it
           ["Zorvex Engg Works", None, "Coimbatore", 2],                         # 7 short form, same district
           ["Plimsolde Textiles", None, None, 2],                                # 8 only LLP is missing
           ["M/s. KZQ Pumps", None, "Tiruppur", 2],                              # 9 similar
           ["Zorvexx Enginering Works", None, None, 2],                          # 10 typing slips
           ["Brand New Widgets Vexora", "U28999TZ2026PTC031245", "Erode", 2],    # 11 new
           ["Nobody Knowsthisone", None, "Erode", 2],                            # 12 no CIN
           ["Kerala Spicex", "U15400KL2019PTC055555", None, 2],                  # 13 another state
           ["Plimsolde Textiles LLP", "AAZ-9999", None, 2]]                     # 14 our name, another number
t = start(LIST); w = where(t)
check("the CIN decides", w[2][:2] == ("have", A) and w[2][2]["how"] == "Same CIN", w[2])
check("but not when the name is something else", w[3][0] == "unsure" and "This CIN belongs to QUILLBRIDGE" in w[3][2]["why"], w[3])
check("the same name in the same district", w[4][:2] == ("have", Q)); check("the same name in another district is asked", w[5][0] == "unsure" and "Chennai" in w[5][2]["why"], w[5])
check("two companies with one name are asked", w[6][0] == "unsure" and {o["id"] for o in w[6][2]["options"]} == {T1, T2}, w[6])
check("short forms", w[7][:2] == ("have", A), w[7]); check("a missing LLP with no district is asked", w[8][0] == "unsure" and "Private Limited" in w[8][2]["why"], w[8])
check("K Z Q is KZQ", w[9][0] == "unsure" and w[9][2]["options"][0]["id"] == K, w[9]); check("typing slips are offered, never decided", w[10][0] == "unsure" and w[10][2]["options"][0]["id"] == A, w[10])
check("a new one with a CIN", w[11][0] == "new"); check("one without", w[12][0] == "nocin", w[12]); check("another state", w[13][0] == "outside"); check("our name with another number is asked", w[14][0] == "unsure" and "another CIN" in w[14][2]["why"], w[14])
e = next(iter(where(start([["Zorvex Engg Works", None, "Coimbatore", 2]])).values())); check("and it says how it knew", e[2]["how"] == "Same name and district", e)
t = start(LIST); n = find(t)["counts"]; check("it opens on what needs a person", find(t)["group"] == "unsure" and sum(n.values()) <= 13, n)

find(t, choices={"10": A, "3": "skip", "12": K, "6": T1}); w = where(t)
check("a choice moves the row", w[3][0] == "skipped" and w[12][:2] == ("have", K) and w[12][2]["how"] == "Chosen by you" and w[6][:2] == ("have", T1), (w[3][:2], w[12][:2]))
find(t, choices={"12": None}); check("and can be taken back", where(t)[12][0] == "nocin")
r = find(t, choices={"3": "new"}, code=400); check("a CIN we have can't be new", "already has this CIN" in r["detail"], r); find(t, choices={"14": "new"}); check("another number can", where(t)[14][0] == "new")
for c in ({"99": A}, {"5": 99999999}, {"5": "drop table"}, {"x": A}, {"5": [1]}, {"5": True}): r = admin.post(f"/admin/import/{t}/find", json={"choices": c}); check(f"nonsense is refused {c}", r.status_code == 400, r.text[:200])
n = find(t)["almost"]; find(t, first=True); w = where(t); check("the same-name ones in one go, and only those", n == 1 and w[8][:2] == ("have", P_) and w[9][0] == "unsure", (n, w[8][:2], w[9][:2]))
check("nobody can open someone else's file", member.post(f"/admin/import/{t}/find", json={}).status_code == 410)

t = start([["Quillbridge Foods Limited", MADE[2][0], None, 5], ["Quillbridge Foods Ltd", None, "Chennai", 5], ["Quillbridge Foods Ltd", MADE[2][0], None, None], ["Twinleaf Agro", MADE[3][0], None, 5], ["Twinleaf Agro", MADE[3][0], None, 7], ["New Oneq", "U28999TZ2026PTC031245", None, 1], ["New Oneq", "U28999TZ2026PTC031245", None, 2]])
r = find(t); check("rows that agree are put together", r["counts"]["have"] == 1 and find(t, group="have")["entries"][0]["rows"] == [2, 3, 4] and find(t, group="have")["entries"][0]["rec"]["district"] == "Chennai", r["counts"])
e = find(t, group="twice")["entries"]; check("rows that disagree are asked, new or not", len(e) == 2 and e[0]["differ"] == ["revenue"], e)
find(t, use={e[0]["key"]: 6}); h = find(t, group="have")["entries"]; check("the chosen row counts", [x["rec"]["revenue"] for x in h] == [5e7, 7e7], h); find(t, use={e[0]["key"]: None}); check("that too can be taken back", find(t)["counts"]["twice"] == 2)
find(t, use={e[0]["key"]: 999}); check("a row from elsewhere settles nothing", find(t)["counts"]["twice"] == 2)
t = start([["Nothing Hereq"]], ["Company name"]); f_ = admin.post(f"/admin/import/{t}/read", json={"match": []}).json(); check("columns come first", find(t, code=400)["detail"].startswith("Match"))
real = db.execute("select name, cin from cbci.company where status='Active' and cin not like 'U99999%' order by md5(name) limit 5000").fetchall()
t = start([[n, c if i % 2 else None, None, 1] for i, (n, c) in enumerate(real)]); s = time.time(); r = find(t); took = time.time() - s; s = time.time(); find(t, choices={"3": "skip"}); again = time.time() - s
check("5,000 real companies: all found, quickly", r["counts"]["new"] == r["counts"]["nocin"] == 0 and r["counts"]["have"] > 4980 and took < 15 and again < 1.5, (r["counts"], took, again)); print("     first %.1f s, after a choice %.2f s" % (took, again))

# ---- the screen
shots = os.environ.get("SHOTS"); path = tempfile.mkdtemp() + "/Expo visitors.xlsx"
Path(path).write_bytes(book([["Firm", "CIN No", "Turnover (Cr)", "Place"], ["Zorvex Engg Works", None, 12.4, "Coimbatore"], ["Zorvexx Enginering", None, 3, "Trichy"], ["KZQ Pumps", None, 4, "Tiruppur"], ["Plimsolde Textiles", None, 4, None], ["Quillbridge Foods", None, 9, None],
                             ["Twinleaf Agro", MADE[3][0], 5, None], ["Twinleaf Agro", MADE[3][0], 7, None], ["Brand New Widgets", "U28999TZ2026PTC031245", 5, "Erode"], ["Nobody Knowsthisone", None, 1, "Salem"], ["Kerala Spicex", "U15400KL2019PTC055555", 1, None]]))
with sync_playwright() as p:
    a = p.chromium.launch().new_page(viewport={"width": 1366, "height": 900}); a.on("pageerror", lambda e: check("no errors on the page", False, e)); a.goto(B)
    a.fill("input[type=email]", "admin@cbci.test"); a.fill("input[type=password]", "local-test-admin"); a.keyboard.press("Enter"); a.wait_for_selector(".count", timeout=60000); a.wait_for_timeout(700)
    snap = lambda n: shots and (a.wait_for_timeout(300), a.screenshot(path=f"{shots}/{n}.png")); tab = lambda n: (a.locator(".tabs button", has_text=n).first.click(), a.wait_for_selector(f".tabs button[aria-pressed=true]:enabled:has-text('{n}')"), a.wait_for_timeout(250)); count = lambda n: int(a.locator(".tabs button", has_text=n).first.locator(".n").inner_text())
    a.click("nav button.admin"); a.set_input_files("input[aria-label='Any other list']", path); a.wait_for_selector("text=How the app reads it"); a.click("button:has-text('Next: find the companies')"); a.wait_for_selector(".case"); snap("f-unsure")
    check("the unclear ones are first", count("Not sure") == 4 and "4" in a.inner_text(".tabs [aria-pressed=true]") and "5 still need you" in a.inner_text(".admin .page"), a.inner_text(".tabs"))
    a.click("button:has-text('Accept 2 with the same name')"); a.wait_for_timeout(500); check("same names in one click", count("Not sure") == 2 and count("Already have") == 3, a.inner_text(".tabs"))
    c = a.locator(".case", has_text="KZQ Pumps"); c.locator(".opt").first.click(); a.wait_for_timeout(500); check("picking one", count("Not sure") == 1)
    c = a.locator(".case", has_text="Zorvexx"); c.locator("text=Find another").click(); a.keyboard.type("quillbridge"); a.wait_for_selector(".finder .opt"); snap("f-find"); check("search finds any company", "QUILLBRIDGE FOODS" in a.inner_text(".finder")); c.locator("text=None of these").click(); a.wait_for_timeout(500)
    check("then the rows that disagree", "Use row 7" in a.inner_text(".flush") and "₹7 Cr" in a.inner_text(".flush"), a.inner_text(".flush")); snap("f-twice"); a.click("button:has-text('Use row 8')"); a.wait_for_timeout(500)
    check("all settled", "Everything is settled" in a.inner_text(".admin .page")); tab("Already have"); snap("f-have"); check("what we have", a.locator(".line").count() == 5 and "Chosen by you" in a.inner_text(".flush"), a.inner_text(".flush"))
    a.locator(".line", has_text="KZQ").locator("text=Undo").click(); a.wait_for_timeout(500); check("undo a choice", count("Not sure") == 1)
    tab("New, no CIN"); a.locator(".line", has_text="Nobody").locator("text=Leave out").click(); a.wait_for_timeout(500); check("left out", count("Left out") == 1)
    a.click("button:has-text('‹ Match columns')"); a.wait_for_selector("h1:has-text('Match columns')"); a.wait_for_selector(".btn.primary:has-text('Next'):enabled"); a.click("button:has-text('Next: find')"); a.wait_for_selector(".tabs"); check("going back keeps the choices", count("Left out") == 1 and count("Not sure") == 1, a.inner_text(".tabs"))
    for wd, h in ((1024, 768), (390, 844)):
        a.set_viewport_size({"width": wd, "height": h})
        for n in ("Not sure", "Already have"): tab(n); snap(f"f{wd}-{n[:3]}"); check(f"nothing sticks out at {wd}, {n}", a.evaluate("document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll('.admin .page *')].every(e => e.getBoundingClientRect().right <= innerWidth + 1)"))
    a.click("button:has-text('Close this file')"); check("closing goes back", a.locator("text=Any other list").is_visible())
check("nothing in the database changed", state() == before, (before, state())); clean_up()
print("ALL PASSED" if not bad else f"{len(bad)} FAILED: {bad}"); sys.exit(bool(bad))
