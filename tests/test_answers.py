"""Questions that get an answer: which is biggest, how many, what is typical, this one or that one. Every number is worked out again in the database.
Needs the app on http://localhost:8000 and a TEST database:  DATABASE_URL=postgresql://... python tests/test_answers.py"""
import os, re, sys
import psycopg
from playwright.sync_api import sync_playwright
if not any(h in os.environ.get("DATABASE_URL", "") for h in ("localhost", "127.0.0.1")): sys.exit("Only on a test database on this computer")
B, bad, shots = "http://localhost:8000", [], os.environ.get("SHOTS")
def check(name, ok, info=""):
    print("PASS" if ok else "FAIL", name, "" if ok else info); ok or bad.append(name)
db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); q = lambda s: db.execute(s).fetchall(); one = lambda s: q(s)[0][0]
def ind(n):   # 1,23,456
    s = str(int(n)); return s if len(s) < 4 else re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", s[:-3]) + "," + s[-3:]
def rs(v):
    a = abs(v); f = lambda x, d: (lambda t: ind(t.split(".")[0]) + ("." + t.split(".")[1].rstrip("0") if "." in t and t.split(".")[1].strip("0") else ""))(f"{x + 1e-9:.{d}f}")
    return ("−" if v < 0 else "") + (f"₹{f(a / 1e7, 0 if a >= 1e10 else 1)} Cr" if a >= 1e7 else f"₹{f(a / 1e5, 1)} L" if a >= 1e5 else f"₹{ind(round(a))}")
TEX = r"(exists(select from unnest(sectors||subsectors) s where s in ('Textile Yarn','Apparel Brands')) or name ~* '\y([a-z]*texs?|textiles?|spinn[a-z]*|spintex[a-z]*|yarns?|fabrics?|weav[a-z]*|knit[a-z]*|cottons?|garments?|apparels?|clothings?|hosier[a-z]*|sizings?|looms?|fashions?)\y')"
MID = "percentile_cont(.5) within group (order by revenue) filter (where revenue>0)"
with sync_playwright() as p:
    br = p.chromium.launch(); a = br.new_context(viewport={"width": 1366, "height": 900}).new_page(); a.on("pageerror", lambda e: check("no errors on the page", False, e)); a.goto(B)
    a.fill("input[type=email]", "member@cbci.test"); a.fill("input[type=password]", "local-test-member"); a.keyboard.press("Enter"); a.wait_for_selector(".count", timeout=60000)
    n = lambda: int(re.sub(r"\D", "", a.inner_text(".count b"))); all_ = n(); snap = lambda k: shots and (a.wait_for_timeout(250), a.screenshot(path=f"{shots}/{k}.png"))
    head = lambda: a.inner_text(".answer").replace("\n", " ") if a.locator(".answer").count() else ""; box = lambda: a.inner_text(".asked") if a.locator(".asked").count() else ""
    bars = lambda: [(x.locator(".l").inner_text(), x.locator("b").inner_text()) for x in a.locator("button.line").all()]
    def ask(t): a.fill("header input", t); a.wait_for_timeout(90); a.keyboard.press("Enter"); a.wait_for_timeout(180)
    # ---- which is biggest
    ask("biggest sector in Chennai"); S = "from cbci.company, unnest(sectors) s where district='Chennai' group by 1"
    byn = q(f"select s, count(*) {S} order by 2 desc, 1 limit 10"); byr = q(f"select s, sum(revenue) filter (where revenue>0) {S} order by 2 desc nulls last limit 10")
    check("both right answers", head() == f"{byn[0][0]} has the most companies, {ind(byn[0][1])}. {byr[0][0]} earns the most, {rs(byr[0][1])} in all.", head())
    check("ten bars by number", bars() == [(s, ind(c)) for s, c in byn], bars()); a.click(".seg button:has-text('Total revenue')"); a.wait_for_timeout(80); check("and by revenue", bars() == [(s, rs(v)) for s, v in byr], (bars(), byr))
    none = one("select count(*) from cbci.company where district='Chennai' and sectors='{}'"); check("says who isn't counted", f"{none} of the" in box() and "two sectors counts in both" in box(), box())
    a.click("button.line >> nth=1"); a.wait_for_timeout(200); check("a bar opens its companies", n() == one(f"select count(*) from cbci.company where district='Chennai' and '{byr[1][0]}'=any(sectors)") and not head() and a.locator(".table").is_visible(), n())
    ask("which district has the most textile companies"); d = q(f"select district, count(*) from cbci.company where {TEX} and district<>'' group by 1 order by 2 desc, 1 limit 10"); check("textile by district", bars() == [(x, ind(c)) for x, c in d] and head() == f"{d[0][0]} has the most textile companies, {ind(d[0][1])}.", (head(), bars())); check("Chennai is flagged", "Chennai may be incomplete" in box())
    ask("textile companies by district"); r = q(f"select district, sum(revenue) filter (where revenue>0), max(revenue) from cbci.company where {TEX} group by 1 order by 2 desc nulls last limit 1")[0]; check("a total that is one giant company says so", r[2] > r[1] / 2 and f"{r[0]} earns the most" in head() and "One company, TITAN COMPANY LIMITED, makes up" in box(), box())
    ask("top 5 districts for loss-making companies"); check("top 5 means five", bars() == [(x, ind(c)) for x, c in q("select district, count(*) from cbci.company where profit<0 and district<>'' group by 1 order by 2 desc limit 5")], bars())
    ask("which district has the highest average revenue"); m = q(f"select district, {MID} v from cbci.company group by 1 having count(*) filter (where revenue>0)>=20 order by 2 desc limit 10"); check("typical revenue by district", bars() == [(x, rs(v)) for x, v in m] and "typical revenue" in head(), (bars(), m))
    ask("most profitable sector in Coimbatore"); g = q("select s, (count(*) filter (where profit>0))::float/count(*) filter (where profit<>0) from cbci.company, unnest(sectors) s where district='Coimbatore' group by 1 having count(*) filter (where profit<>0)>=20 order by 2 desc limit 1")[0]; check("share in profit", head().startswith(g[0]) and f"{g[1] * 100:.1f}".removesuffix(".0") + "%" in head(), (head(), g))
    ask("which town has the most knitting companies"); check("by town", "Coimbatore has the most knitting companies" in head(), head()); ask("smallest sector in Ariyalur"); check("smallest first", "fewest companies, 1 each" in head() and bars()[0][1] == "1", (head(), bars()[:2]))
    ask("how many districts have textile companies"); k = one(f"select count(distinct nullif(district,'')) from cbci.company where {TEX}"); check("how many districts", head().startswith(f"{k} districts have textile companies."), head())
    # ---- how many
    ask("how many textile companies in Erode earn above 50 crore"); k = one(f"select count(*) from cbci.company where {TEX} and district='Erode' and revenue>=5e8"); check("how many", head() == f"{k} textile companies in Erode with revenue of ₹50 Cr or more." and n() == k, head())
    ask("number of companies started in 2020"); x = q("select count(*), count(*) filter (where status='Active'), count(*) filter (where revenue>0) from cbci.company where extract(year from inc)=2020")[0]; t = a.inner_text(".stats"); check("the figures under it", head() == f"{ind(x[0])} companies started in 2020." and ind(x[1]) in t and ind(x[2]) in t, (head(), t))
    ask("how many companies"); check("the whole list", head() == f"{ind(all_)} companies." and a.locator(".asked").is_visible(), head())
    # ---- typical
    ask("average revenue of textile companies in Erode"); m = q(f"select {MID}, avg(revenue) filter (where revenue>0), sum(revenue) filter (where revenue>0), count(*) filter (where revenue>0), count(*) from cbci.company where {TEX} and district='Erode'")[0]
    check("typical and average", head() == f"The typical textile company in Erode earns {rs(m[0])} a year. The average is {rs(m[1])}." and rs(m[2]) in a.inner_text(".stats") and f"the {m[3]} of {m[4]} that have" in box(), (head(), m))
    ask("total profit of companies in Salem"); v = one("select sum(profit) from cbci.company where district='Salem'"); check("a total", rs(v) in head(), (head(), rs(v))); ask("what is the average paid up capital of companies in Karur"); v = q("select percentile_cont(.5) within group (order by cap), avg(cap) from cbci.company where district='Karur'")[0]; check("paid-up capital", rs(v[0]) in head() and rs(v[1]) in head(), (head(), v))
    # ---- this one or that one
    ask("Erode or Tiruppur in textile"); T = lambda d: q(f"select count(*), count(*) filter (where status='Active'), sum(revenue) filter (where revenue>0), {MID}, count(*) filter (where revenue>=5e8) from cbci.company where {TEX} and district='{d}'")[0]; e, t = T("Erode"), T("Tiruppur"); rows = [x.locator("td").all_inner_texts() for x in a.locator(".flat tbody tr").all()]
    check("side by side", [r[1:] for r in rows[:5]] == [[ind(e[0]), ind(t[0])], [ind(e[1]), ind(t[1])], [rs(e[2]), rs(t[2])], [rs(e[3]), rs(t[3])], [ind(e[4]), ind(t[4])]], rows); check("who has more, whose are larger", head() == "Tiruppur has more textile companies. Erode’s are larger.", head()); snap("w-two")
    a.click(".flat th button:has-text('Erode')"); a.wait_for_timeout(150); check("a name opens its companies", n() == e[0] and not head())
    for s, want in (("compare Erode and Tiruppur", "Erode has more companies"), ("is Erode bigger than Tiruppur in textile", "Tiruppur has more textile"), ("textile vs food companies in Erode", "more textile companies in Erode"), ("Coimbatore vs Erode vs Tiruppur textile", "Coimbatore has the most textile")): ask(s); check(s, want in head(), head())
    # ---- it follows the filters, and what stays a list
    H = r"(subsectors && array['Hospitals','Hospital Chains','Clinics','Clinic Chains'] or name ~* '\y(hospitals?|clinics?|nursing homes?|medical cent(re|er)s?|eye cares?|dental cares?)\y')"
    ask("how many hospitals"); k = one(f"select count(*) from cbci.company where {H}"); check("hospitals are hospitals and clinics only", n() == k, (n(), k))
    for small, wide in (("hospitals", "healthcare companies"), ("schools", "education companies"), ("steel companies", "metal companies"), ("advertising companies", "media companies"), ("printing companies", "packaging companies")): ask("how many " + small); x = n(); ask("how many " + wide); check(f"{small} and {wide} are not the same", 0 < x < all_ and x != n(), (x, n()))
    ask("how many hospitals in Madurai"); h = n(); a.click(".asked .chip:has-text('Madurai')"); a.wait_for_timeout(150); check("taking a filter off changes the answer", n() > h and head() == f"{ind(n())} hospitals.", head()); a.click(".chips button:has-text('Clear all')"); check("clear all ends it", not head() and n() == all_)
    for s in ("spinning mills in Dindigul or Theni", "which spinning mills in Erode have turnover over 200 crores", "10 largest food companies in Salem", "companies in the auto sector in Chennai", "food or dairy companies in Erode"): ask(s); check(f"still a list: {s}", not head() and a.locator(".asked").is_visible() and a.locator(".table").is_visible(), head())
    a.click(".chips button:has-text('Clear all')"); before = n()
    for s, w in (("which sector is growing fastest in Chennai", "one year only"), ("which sector should we invest in", "can’t explain or advise"), ("compare KPR and LMW mills", "can’t explain or advise")): ask(s); check(f"can't: {s}", a.locator(".asked.bad").is_visible() and w in box() and n() == before and not head(), box())
    a.click("nav button:has-text('Pipeline')"); ask("biggest district"); check("from another page, with no filter at all", "Coimbatore has the most companies" in head(), head()); a.click("text=See insights"); a.wait_for_timeout(300); check("Insights still opens", a.locator(".chartbox").is_visible() and not head()); a.click("nav button.companies"); a.wait_for_timeout(200); check("and the answer is there on coming back", "Coimbatore" in head(), head())
    a.focus("button.line >> nth=0"); a.keyboard.press("Enter"); a.wait_for_timeout(150); check("bars work from the keyboard", n() == one("select count(*) from cbci.company where district='Coimbatore'"))
    for w, hh in ((1024, 768), (390, 844), (360, 700)):
        a.set_viewport_size({"width": w, "height": hh})
        for i, s in enumerate(("biggest sector in Chennai", "Coimbatore vs Erode vs Tiruppur vs Tiruchirappalli textile", "average revenue of textile companies in Erode", "which district has the highest average revenue")):
            ask(s); wide = a.evaluate("[...document.querySelectorAll('.answers *, header *')].filter(e => e.offsetParent && !e.closest('.table') && (e.getBoundingClientRect().right > innerWidth + 1 || e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== 'inline' && getComputedStyle(e).overflowX !== 'visible' && !e.matches('input,.answers'))).map(e => e.className + ' ' + e.innerText.slice(0, 30))"); check(f"fits at {w}: {s}", not wide and a.evaluate("document.documentElement.scrollWidth <= innerWidth"), wide); snap(f"w{w}-{i}")
    a.click(".onlist"); a.wait_for_timeout(150); check("on a phone, one press shows the list", a.locator(".table").is_visible() and not head()); br.close()
print("ALL PASSED" if not bad else f"{len(bad)} FAILED: {bad}"); sys.exit(bool(bad))
