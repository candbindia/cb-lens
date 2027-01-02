"""Harder questions, read by AI. A stand-in plays the AI here, so this costs nothing and sends nothing out; tests/try_groq.py asks the real one.
Starts its own app on port 8010. Needs a TEST database:  DATABASE_URL=postgresql://... python tests/test_ask_ai.py"""
import http.server, json, os, re, subprocess, sys, threading, time
from pathlib import Path
import httpx, psycopg
from playwright.sync_api import sync_playwright
if not any(h in os.environ.get("DATABASE_URL", "") for h in ("localhost", "127.0.0.1")): sys.exit("Only on a test database on this computer")
ROOT, bad, shots = Path(__file__).parents[1], [], os.environ.get("SHOTS")
def check(name, ok, info=""):
    print("PASS" if ok else "FAIL", name, "" if ok else info); ok or bad.append(name)
db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); one = lambda q, *a: db.execute(q, a or None).fetchone()[0]

# ---------- the stand-in
BLANK = {"kind": "find companies", "business": [], "places": [], **{f"{k}_{e}": None for k in ("revenue", "net_profit", "paid_up_capital", "authorised_capital", "equity_raised") for e in ("min", "max")},
         "started_from": None, "started_to": None, "profit_or_loss": "any", "status": "any", "company_type": "any", "ipo_size": "any", "order": "any", "team": [], "guesses": [], "left_out": []}
g = lambda w, f: {"words": w, "field": f}
MID = {"business": ["food"], "places": ["Salem", "Namakkal", "Dharmapuri"], "revenue_min": 50, "revenue_max": 500, "guesses": [g("mid-size", "revenue"), g("near Salem", "places")]}
FORMS = {
    "mid-size food makers near Salem": MID,
    "companies that supply to big hospitals": {"business": ["medical equipment"], "revenue_min": 500, "guesses": [g("supply to big hospitals", "business")], "left_out": []},
    "promising old textile mills in Erode above 50 crore": {"business": ["textile"], "places": ["Erode"], "paid_up_capital_min": 50, "started_to": 2001, "revenue_min": 10, "guesses": [g("old", "started")], "left_out": ["promising"]},
    "young organic food brands in the Kongu belt": {"business": ["food"], "places": ["Coimbatore", "Erode"], "started_from": 2022, "guesses": [g("young", "started"), g("Kongu belt", "places")]},
    "what should our sales team target in Karur": {"kind": "explain or advise"},
    "wonderful zorbing outfits": {"left_out": ["wonderful zorbing outfits"]},
    "marked warm ones in the Kongu belt": {"places": ["Coimbatore", "Erode", "Tiruppur", "Atlantis"], "team": [{"column": "Ask lead", "choice": "Warm"}, {"column": "Password", "choice": "x"}], "guesses": [g("Kongu belt", "places"), g("marked warm", "team")]},
    "odd answers please for Salem folk": {"business": ["<img src=x onerror=alert(1)>", 7], "places": "Salem", "revenue_min": "50", "started_from": 99999, "status": "deleted", "order": "drop table", "guesses": [{"words": "<b>odd</b>", "field": "status"}, "x"], "left_out": ["odd answers <script>"]},
}
seen, how = [], {"do": "ok", "wait": 0}
class Fake(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); seen.append((b, dict(self.headers))); q = b["messages"][-1]["content"]; time.sleep(how["wait"]); do = how["do"]
        code, extra, text = 200, {}, json.dumps({"choices": [{"message": {"content": json.dumps({**BLANK, **FORMS.get(q, {})}) if do == "ok" else "sorry, no"}}]})
        if do == "minute": code, extra, text = 429, {"retry-after": "1"}, "{}"
        if do == "day": code, extra, text = 429, {"retry-after": "4000"}, "{}"
        if do == "down": code, text = 500, "oops"
        if do == "slip": how["do"] = "ok"; code, text = 400, '{"error":{"message":"Generated JSON does not match the expected schema."}}'
        self.send_response(code); [self.send_header(k, v) for k, v in extra.items()]; self.end_headers()
        try: self.wfile.write(text.encode())
        except OSError: pass
fake = http.server.ThreadingHTTPServer(("127.0.0.1", 8011), Fake); threading.Thread(target=fake.serve_forever, daemon=True).start()

env = {**os.environ, "AUTH_MODE": "local", "GROQ_API_KEY": "test-key-123", "AI_URL": "http://127.0.0.1:8011/v1", "AI_PER_PERSON": "30"}
def start():
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8010"], cwd=ROOT / "backend", env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for _ in range(80):
        try: httpx.get("http://127.0.0.1:8010/api/config"); return p
        except httpx.HTTPError: time.sleep(.25)
    sys.exit("the app did not start")
db.execute("delete from cbci.custom_column where label='Ask lead'"); db.execute("""insert into cbci.custom_column(key,label,type,options,created_by) values('c9_ask_lead','Ask lead','dropdown','["Hot","Warm"]','test')""")
app = start(); db.execute("delete from cbci.ask_day"); B = "http://127.0.0.1:8010"; used = lambda: one("select coalesce(sum(n),0) from cbci.ask_day")
def client(who):
    t = httpx.post(B + "/api/login", json={"email": f"{who}@cbci.test", "password": f"local-test-{who}"}).json()["token"]; return httpx.Client(base_url=B + "/api", headers={"Authorization": "Bearer " + t}, timeout=60)
try:
    member = client("member"); post = lambda q: member.post("/ask", json={"q": q})
    # ---------- the server
    check("nobody asks without signing in", httpx.post(B + "/api/ask", json={"q": "hello there"}).status_code == 401)
    check("too short or too long is refused", post("a").status_code == 400 and post("x" * 301).status_code == 400 and not seen)
    r = post("mid-size food makers near Salem").json(); body, heads = seen[0]; sent = json.dumps(body)
    check("the form comes back", r["state"] == "ok" and r["form"]["revenue"] == [50, 500] and r["form"]["places"] == MID["places"], r)
    names = [x[0] for x in db.execute("select name from cbci.company where length(name) > 12 order by revenue desc nulls last limit 3000")]
    check("no company, person or email is sent", not any(n in sent for n in names) and "@" not in sent and "member" not in sent)
    check("the prompt is short", len(sent) < 7600, len(sent)); check("the key goes only in the header", "test-key-123" not in sent and heads["Authorization"] == "Bearer test-key-123")
    check("the key is never given to the browser", all("test-key" not in member.get(p).text for p in ("/me", "/config")) and "test-key" not in json.dumps(r) and member.get("/me").json()["ai"] is True)
    check("strict form asked for", body["response_format"]["json_schema"]["strict"] and set(body["response_format"]["json_schema"]["schema"]["required"]) == set(BLANK), body["response_format"])
    n = len(seen); post("Mid-size  food makers near salem"); check("the same question is not paid for twice", len(seen) == n and used() == 1, (len(seen), used()))
    f = post("odd answers please for Salem folk").json()["form"]; check("anything outside the form is thrown away", f["places"] == [] and f["revenue"] == [None, None] and f["started"] == [None, None] and f["status"] == f["order"] == "any", f)
    f = post("marked warm ones in the Kongu belt").json()["form"]; check("only real team columns and choices", f["team"] == [{"key": "c9_ask_lead", "choice": "Warm"}], f["team"])
    for do, want in (("junk", "busy"), ("down", "busy"), ("minute", "busy")): how["do"] = do; u = used(); check(f"{do}: says try again, and it isn't counted", post(f"some {do} question").json()["state"] == want and used() == u)
    n, u = len(seen), used(); how["do"] = "ok"; time.sleep(1.1); how["do"] = "slip"; r = post("a form filled in wrongly").json(); check("a wrongly filled form is asked for once more, and counted once", r["state"] == "ok" and len(seen) == n + 2 and used() == u + 1, (r, len(seen) - n, used() - u)); how["do"] = "minute"; post("some minute question again")
    n = len(seen); post("again at once"); check("it waits when told to", len(seen) == n); time.sleep(1.1); how["do"] = "day"; check("the day's questions used up", post("one more question").json()["state"] == "used"); n = len(seen); check("and it stops asking", post("and another").json()["state"] == "used" and len(seen) == n)
    app.terminate(); log = app.communicate()[0]; check("the key is not in the log", "test-key" not in log, log[-400:]); how["do"] = "ok"; app = start(); member = client("member")
    db.execute("update cbci.ask_day set n=30"); r = post("a fresh question for today").json(); check("each person has a share", r == {"state": "limit", "each": 30}, r); check("someone else still can", client("admin").post("/ask", json={"q": "a fresh question for today"}).json()["state"] == "ok"); db.execute("delete from cbci.ask_day")
    got = []; ts = [threading.Thread(target=lambda i=i: got.append(client("member").post("/ask", json={"q": f"question number {i}"}).json()["state"])) for i in range(8)]; db.execute("insert into cbci.ask_day select (now() at time zone 'Asia/Kolkata')::date,'member@cbci.test',26"); [t.start() for t in ts]; [t.join() for t in ts]; check("the share holds when asked at once", sorted(got) == ["limit"] * 4 + ["ok"] * 4, got); db.execute("delete from cbci.ask_day")
    check("the questions themselves are not kept", [x[0] for x in db.execute("select column_name from information_schema.columns where table_name='ask_day' order by 1")] == ["day", "n", "who"]); check("the new table is closed to the public API", one("select relrowsecurity from pg_class where relname='ask_day'"))

    # ---------- the screen
    with sync_playwright() as p:
        br = p.chromium.launch(); a = br.new_context(viewport={"width": 1366, "height": 900}).new_page(); a.on("pageerror", lambda e: check("no errors on the page", False, e)); a.on("dialog", lambda d: check("nothing from the AI runs", False)); a.goto(B)
        a.fill("input[type=email]", "member@cbci.test"); a.fill("input[type=password]", "local-test-member"); a.keyboard.press("Enter"); a.wait_for_selector(".count", timeout=60000)
        count = lambda: int(re.sub(r"\D", "", a.inner_text(".count b"))); all_ = count(); box = lambda: a.inner_text(".asked"); chips = lambda: sorted(x.removesuffix(" ×") for x in a.locator(".asked .chip").all_inner_texts()); snap = lambda n: shots and (a.wait_for_timeout(250), a.screenshot(path=f"{shots}/{n}.png"))
        def ask(q, wait=True):
            a.fill("header input", q); a.wait_for_timeout(120); a.keyboard.press("Enter"); a.wait_for_timeout(150)
            if wait: a.wait_for_selector(".asked:has-text('AI is reading')", state="detached")
        a.click("header input"); a.wait_for_selector("text=never the companies"); snap("g-empty"); n = len(seen)
        ask("textile companies in Erode above ₹50 Cr"); check("a simple question isn't sent", len(seen) == n and "Read by AI" not in box())
        for q in ("fast-growing textile companies in Tiruppur", "companies not in Chennai", "companies with more than 500 employees", "why is Noyyal Precision Pumps losing money?"): ask(q)
        check("nor one that no filter can do", len(seen) == n, [x[0]["messages"][-1]["content"] for x in seen[n:]]); check("why: says what Ask does", "can’t explain or advise" in box(), box())
        how["wait"] = 1.2; ask("mid-size food makers near Salem", False); snap("g-reading"); check("the part the app knows is there at once", "AI is reading the rest" in box() and "Salem" in chips(), box())
        a.wait_for_selector("text=Read by AI, please check"); how["wait"] = 0; snap("g-ai")
        check("then the AI's part", chips() == ["Dharmapuri", "Namakkal", "Revenue ₹ Cr 50 to 500", "Salem", "What they do: food makers"] and "also set" not in box(), (chips(), box())); check("it says what it assumed", "“mid-size” was read as revenue ₹50 Cr to ₹500 Cr." in box() and box().lower().count("near salem” was read as salem, namakkal and dharmapuri") == 1, box()); check("nothing left out", "Left out" not in box(), box())
        ask("companies that supply to big hospitals"); snap("g-supply"); check("a better business replaces the wrong one", "What they do: medical equipment" in chips(), box()); check("what the AI set without saying so is told", "The AI also set: revenue from ₹500 Cr" in box(), box())
        ask("promising old textile mills in Erode above 50 crore"); snap("g-mixed"); check("the app's own reading wins", chips() == ["Erode", "Incorporated up to 2001", "Revenue ₹ Cr from 50", "What they do: textile"], chips()); check("and the rest is left out", "Left out: “promising”" in box(), box())
        ask("young organic food brands in the Kongu belt"); check("a word nobody explained is never dropped", "Left out: “organic”" in box() and "young”" not in box().split("Left out")[1], box())
        ask("marked warm ones in the Kongu belt"); check("team columns work", "Warm" in chips() and "Tiruppur" in chips(), box())
        FORMS["mid-size textile companies"] = {"business": ["textile"], "revenue_min": 50, "revenue_max": 500, "guesses": [g("mid-size", "revenue")]}; ask("mid-size textile companies by district")
        check("an answer whose filters the AI read", seen[-1][0]["messages"][-1]["content"] == "mid-size textile companies" and "Read by AI" in box() and "Revenue ₹ Cr 50 to 500" in chips() and "Coimbatore is biggest both ways: 78 textile companies" in box() and a.locator(".line").count() == 10, (seen[-1][0]["messages"][-1]["content"], box())); snap("g-answer")
        a.click(".chips button:has-text('Clear all')"); ask("wonderful zorbing outfits"); check("nothing it can do: the list stays", a.locator(".asked.bad").is_visible() and count() == all_, box()); snap("g-none")
        ask("odd answers please for Salem folk"); check("odd text is only text", not a.locator(".asked img, .asked script").count() and "Salem" in chips(), box())
        # ---------- when it doesn't answer
        how["do"] = "down"; ask("strange wooden toys in Erode"); check("down: the app's part stays, with a way to try again", "didn’t answer" in box() and "Erode" in chips() and a.locator(".asked >> text=Try again").is_visible(), box()); snap("g-down"); FORMS["strange wooden toys in Erode"] = {"business": ["toy"], "places": ["Erode"], "guesses": [g("strange wooden toys", "business")]}; how["do"] = "ok"; a.click(".asked >> text=Try again"); a.wait_for_timeout(500); check("and trying again works", "didn’t answer" not in box(), box())
        how["wait"] = 1; ask("odd mid-size mills in Karur", False); a.click(".asked .chip >> nth=0"); a.wait_for_timeout(1500); check("filters changed meanwhile are not overwritten", not a.locator(".asked").count() or "You changed the filters" in box() , a.locator(".asked").count() and box())
        ask("odd mid-size mills in Theni", False); a.fill("header input", ""); a.wait_for_timeout(1300); check("a cleared question doesn't come back", not a.locator(".asked").count()); how["wait"] = 0
        how["do"] = "day"; ask("weird little mills in Karur"); check("used up: the list still works", "used up" in box() and "Karur" in chips(), box()); snap("g-used"); a.click(".chips button:has-text('Clear all')"); ask("quirky zorb outfits indeed"); check("used up, and nothing the app could read", a.locator(".asked.bad").is_visible() and "used up" in box() and count() == all_, box()); snap("g-usedbad")
        n = len(seen); a.click(".asked >> text=Change question"); ask("hospitals in Madurai"); check("simple questions still work", "Madurai" in chips() and len(seen) == n)
        # ---------- the two new filters
        ask("textile companies with profit above 10 crore"); check("net profit", count() == one("select count(*) from cbci.company where profit>=1e8 and id = any(%s)", [x[0] for x in db.execute(r"select id from cbci.company where exists(select from unnest(sectors||subsectors) s where s in ('Textile Yarn','Apparel Brands')) or name ~* '\y([a-z]*tex|textiles?|spinn[a-z]*|spintex[a-z]*|yarns?|fabrics?|weav[a-z]*|knit[a-z]*|cottons?|garments?|apparels?|clothings?|hosier[a-z]*|sizings?|looms?|fashions?)\y'")]), count())
        ask("authorised capital above 10 lakhs in madurai"); check("authorised capital", count() == one("select count(*) from cbci.company where auth_cap>=1e6 and district='Madurai'"), count()); a.set_viewport_size({"width": 1800, "height": 900}); a.click(".tools >> text=Columns"); a.locator(".picks label", has_text="Authorised capital").click(); a.wait_for_timeout(200); a.keyboard.press("Escape"); check("it can be a column", "Authorised capital" in a.inner_text(".table")); snap("g-auth")
        app.terminate(); app.communicate(); app = start(); how["do"] = "ok"; a.evaluate("sessionStorage.clear()"); a.goto(B); a.fill("input[type=email]", "member@cbci.test"); a.fill("input[type=password]", "local-test-member"); a.keyboard.press("Enter"); a.wait_for_selector(".count", timeout=60000)
        for w, h in ((1024, 768), (390, 844), (360, 700)):
            a.set_viewport_size({"width": w, "height": h}); ask("mid-size food makers near Salem"); snap(f"g{w}"); check(f"fits at {w}", a.evaluate("document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll('.asked *, header *')].every(e => e.getBoundingClientRect().right <= innerWidth + 1)")); check(f"says it was the AI at {w}", a.locator("text=Read by AI, please check").is_visible())
        br.close()
finally:
    app.terminate(); db.execute("delete from cbci.custom_column where label='Ask lead'"); db.execute("delete from cbci.ask_day")
print("ALL PASSED" if not bad else f"{len(bad)} FAILED: {bad}"); sys.exit(bool(bad))
