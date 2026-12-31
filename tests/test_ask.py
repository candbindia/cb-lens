"""Asking in the search box, and the “What they do” filter. No AI. Needs the app on http://localhost:8000 and a TEST database:
   DATABASE_URL=postgresql://... python tests/test_ask.py"""
import os, sys, re
import psycopg
from playwright.sync_api import sync_playwright
if not any(h in os.environ.get("DATABASE_URL", "") for h in ("localhost", "127.0.0.1")): sys.exit("Only on a test database on this computer")
B, bad, shots = "http://localhost:8000", [], os.environ.get("SHOTS")
def check(name, ok, info=""):
    print("PASS" if ok else "FAIL", name, "" if ok else info); ok or bad.append(name)
db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); one = lambda q: db.execute(q).fetchone()[0]
W = "What they do: "; R = "Revenue ₹ Cr "; I = "Incorporated "; P = "Paid-up capital ₹ Cr "; NP = "Net profit ₹ Cr "; AC = "Authorised capital ₹ Cr "; Y = 0
from datetime import date; Y = date.today().year
# question | the filters it should set | what it should say it left out
QS = f"""textile companies in Erode above ₹50 Cr | {W}textile, Erode, {R}from 50 |
fast-growing textile companies in Tiruppur | {W}textile, Tiruppur | fast-growing
loss-making companies in Chennai started after 2015 | Made a loss, Chennai, {I}from 2016 |
10 largest food companies in Salem | {W}food, Salem |
pharma companies in chennai with turnover between 100 and 500 crore | {W}pharma, Chennai, {R}100 to 500 |
companies in Coimbatur over 100cr | Coimbatore, {R}from 100 |
IT companies in Coimbatore | {W}software, Coimbatore |
hospitals in Madurai | {W}hospitals, Madurai |
pump manufacturers in Coimbatore above 10 crores | {W}pump, Coimbatore, {R}from 10 |
spinning mills in Dindigul or Theni | {W}spinning mills, Dindigul, Theni |
SME IPO candidates in Coimbatore | SME-scale, Coimbatore |
mainboard ready companies | Mainboard-scale |
best companies for ipo in coimbatore | Mainboard-scale, SME-scale, Coimbatore | best
profitable auto component companies in Hosur | {W}auto component, Made a profit, Hosur |
textile companies except in Tiruppur | {W}textile | except in tiruppur
active LLPs in Salem | Active, Limited Liability Partnership, Salem |
companies incorporated in 2020 | {I}2020 |
companies less than 5 years old in Chennai | Chennai, {I}from {Y - 5} |
solar companies above 50 lakhs | {W}solar, {R}from 0.5 |
rice mills in Thanjavur below 20 cr | {W}rice mills, Thanjavur, {R}up to 20 |
fireworks in Sivakasi | {W}fireworks, Sivakasi |
private limited companies in Erode with paid up capital above 5 crore | Private Limited Company, Erode, {P}from 5 |
companies with equity raised above 10 cr | Equity raised ₹ Cr from 10 |
most profitable chemical companies | {W}chemical |
gold jewellery shops in Trichy | {W}jewellery, Tiruchirappalli |
companies in Hosur and Salem | Krishnagiri, Salem |
companies in Perundurai, Erode | Perundurai |
companies that supply to big hospitals | {W}hospitals | supply, big
₹100 crore companies in Madurai | Madurai, {R}from 100 |
500 to 1000 crore textile | {W}textile, {R}500 to 1000 |
companies with no revenue in Salem | Salem, {R}blank |
engineering colleges in Coimbatore | {W}engineering colleges, Coimbatore |
textile machinery makers in Coimbatore | {W}machinery, Coimbatore | textile
i want food or dairy companies in Erode, Namakkal and Salem with revenue above 100 crore | {W}food, dairy, Erode, Namakkal, Salem, {R}from 100 |
companies above 100 crore but below 500 crore in Tiruchirappalli | Tiruchirappalli, {R}100 to 500 |
Companies making profit in Karur started between 2000 and 2010 | Karur, Made a profit, {I}2000 to 2010 |
textile companies Coimbatore ₹10-50 Cr | {W}textile, Coimbatore, {R}10 to 50 |
companies in 641001 | PIN code 641001 |
companies in tamil nadu above 1000 crore | {R}from 1000 |
over 20 years old engineering companies in Coimbatore above 25 crore | {W}engineering, Coimbatore, {R}from 25, {I}up to {Y - 20} |
active textile companies in Tiruppur, not Avinashi | Active, {W}textile, Tiruppur | not avinashi
textile companies with profit above 10 crore | {W}textile, {NP}from 10 |
insolvent companies in Coimbatore | Under CIRP, Coimbatore |
coir exporters near Pollachi | {W}coir, Pollachi |
leather exporters around Vellore with more than 50 crore sales | {W}leather, Vellore, Ranipet, Tirupattur, {R}from 50 |
paid up capital equals to 10 lakhs | {P}0.1 |
companies in Madurai with paid up capital = 10 lakhs | Madurai, {P}0.1 |
paid up capital is exactly 7 lakhs in Salem | Salem, {P}0.07 |
authorised capital equal to 1 crore in Erode | Erode, {AC}1 |
revenue >= 50 cr in Karur | Karur, {R}from 50 |
textile companies near Erode | {W}textile, Erode, Tiruppur, Namakkal, Karur |
who are the biggest builders in Chennai | {W}builders, Chennai |
companies registered last year in Coimbatore | Coimbatore, {I}{Y - 1} |
give 20 loss making textile mills | {W}textile, Made a loss |
pvt ltd pharma cos in Chennai 50-250 cr | {W}pharma, Private Limited Company, Chennai, {R}50 to 250 |
transport companies in Namakkal with profit | {W}transport, Made a profit, Namakkal |
food companies in Madurai that are not loss making | {W}food, Made a profit, Madurai |
big rice mills in Thanjavur | {W}rice mills, Thanjavur | big
hosur engineering companies revenue above 75cr | {W}engineering, Hosur, {R}from 75 |
profit companies in tiruppur | Made a profit, Tiruppur |
loss companies in Tiruppur | Made a loss, Tiruppur |
companies in Salem making profits | Made a profit, Salem |
profit earning mills in Dindigul | Made a profit, Dindigul |
not profitable companies in Madurai | Made a loss, Madurai |
companies by profit in Erode | Erode |
paid-up capital greater 10 lakhs in madurai | Madurai, {P}from 0.1 |
paid up capital 10 lakhs above in Madurai | Madurai, {P}from 0.1 |
paidup capital of 10 lakhs in madurai | Madurai, {P}from 0.1 |
companies in madurai with share capital not less than 10 lakhs | Madurai, {P}from 0.1 |
less than 1 lakh paid up capital in Erode | Erode, {P}up to 0.01 |
companies above 100 crore with paid up capital above 5 crore | {R}from 100, {P}from 5 |
authorised capital above 10 lakhs in madurai | Madurai, {AC}from 0.1 |
net profit between 1 and 5 crore in Erode | Erode, {NP}1 to 5 |
companies with loss above 5 crore in Chennai | Chennai, Made a loss, {NP}up to -5 |
textile above 50 crore loss making | {W}textile, {R}from 50, Made a loss |
above 10 crore profit making companies in Salem | Salem, {R}from 10, Made a profit |
debt free companies above 50 crore | {R}from 50 | debt free
revenue not more than 5 crore in Karur | Karur, {R}up to 5 |
turnover greater 50 crore textile Erode | {W}textile, Erode, {R}from 50 |
textile companies above 5 million dollars | {W}textile | above 5 million, dollars
companies in Erode with capital that looks like 10 lakhs | Erode | 10 lakhs, capital, looks"""
NO = ["why is Noyyal Precision Pumps losing money?", "companies not in Chennai", "companies with 20% margin", "compare KPR and LMW mills", "companies with more than 500 employees"]
with sync_playwright() as p:
    br = p.chromium.launch(); a = br.new_context(viewport={"width": 1366, "height": 900}).new_page(); a.on("pageerror", lambda e: check("no errors on the page", False, e)); a.goto(B)
    a.fill("input[type=email]", "member@cbci.test"); a.fill("input[type=password]", "local-test-member"); a.keyboard.press("Enter"); a.wait_for_selector(".count", timeout=60000)
    snap = lambda n: shots and (a.wait_for_timeout(250), a.screenshot(path=f"{shots}/{n}.png")); n = lambda: int(re.sub(r"\D", "", a.inner_text(".count b"))); all_ = n()
    def ask(q): a.fill("header input", q); a.keyboard.press("Enter"); a.wait_for_timeout(90)
    a.click("header input"); a.wait_for_selector("text=You can ask for a list"); snap("i-empty"); a.fill("header input", "textile companies in Erode above ₹50 Cr"); a.wait_for_timeout(150)
    check("a question is offered, and the list waits", a.locator(".ask").is_visible() and n() == all_, n()); snap("i-ask"); a.keyboard.press("Enter"); a.wait_for_timeout(250); snap("i-answer")
    TAG = "exists(select from unnest(sectors||subsectors) s where s in ('Textile Yarn','Apparel Brands'))"; NAME = r"name ~* '\y([a-z]*tex|textiles?|spinn[a-z]*|spintex[a-z]*|yarns?|fabrics?|weav[a-z]*|knit[a-z]*|cottons?|garments?|apparels?|clothings?|hosier[a-z]*|sizings?|looms?|fashions?)\y'"
    IN = "district='Erode' and revenue >= 5e8"; want = one(f"select count(*) from cbci.company where {IN} and ({TAG} or {NAME})"); byname = one(f"select count(*) from cbci.company where {IN} and not {TAG} and {NAME}")
    check("the count is right, worked out another way", n() == want, (n(), want)); check("it says how many the name found", f"{byname} of these were found by a word in the name" in a.inner_text(".asked"), a.inner_text(".asked")); check("the table shows the word", a.locator("text=/Found by “.+” in the name/").count() > 0)
    blank = one(f"select count(*) from cbci.company where district='Erode' and revenue is null and ({TAG} or {NAME})"); check("and how many have no figure", f"{blank:,} more match" in a.inner_text(".asked").replace("more match but have", "more match but have"), (blank, a.inner_text(".asked"))); a.click("text=Show them too"); a.wait_for_timeout(200); check("which can be shown", n() == want + blank, n())
    ok = 0
    for line in QS.split("\n"):
        q, f, left = (x.strip() for x in (line + " |").split("|")[:3]); ask(q); got = sorted(x.removesuffix(" ×") for x in a.locator(".asked .chip").all_inner_texts()); t = a.inner_text(".asked") if a.locator(".asked").count() else ""
        exp = []; [exp.append(x) for x in re.split(r", (?!dairy)", f)]; miss = re.search(r"Left out: “(.*)”\.", t); miss = miss[1].replace("”, “", ", ") if miss else ""; good = got == sorted(exp) and miss == left; ok += good
        if not good: check(q, False, (got, sorted(exp), miss, left))
    check(f"{ok} of {len(QS.split(chr(10)))} questions read right", ok == len(QS.split("\n")))
    ask("textile in Erode"); before = n()
    for q in NO: ask(q); check(f"can’t: {q}", a.locator(".asked.bad").is_visible() and n() == before and a.locator(".chip").count() == 2, (a.inner_text(".tools"), n())); q == NO[1] and snap("i-no")
    a.click("text=Change question"); check("change question goes back to the box", a.evaluate("document.activeElement.value") == NO[-1])
    for q, k in (("smallest companies in Karur", "Revenue ↑"), ("newest companies in Karur", "Since ↓")): ask(q); check(f"order: {q}", k in a.inner_text(".th"), a.inner_text(".th"))
    # ---- names still come first
    ask("textile in Erode"); a.fill("header input", "SHANTHI GEARS"); a.wait_for_timeout(200); check("a name searches the whole list again", n() >= 1 and "SHANTHI GEARS" in a.inner_text(".body") and not a.locator(".asked").count(), n()); a.fill("header input", ""); a.wait_for_timeout(150); check("and clearing it brings all back", n() == all_, n())
    a.fill("header input", "textile"); a.wait_for_timeout(200); check("one word filters names, and can be asked", 0 < n() < 2000 and a.locator(".ask").is_visible(), n()); m = n(); a.keyboard.press("Enter"); a.wait_for_timeout(150); check("Enter alone leaves the names", n() == m); a.keyboard.press("ArrowDown"); a.keyboard.press("Enter"); a.wait_for_timeout(200); check("arrow and Enter asks", n() > m and a.locator(".asked").is_visible(), n())
    a.click("nav button:has-text('Pipeline')"); a.fill("header input", "hospitals in Madurai"); a.wait_for_timeout(200); snap("i-other"); a.keyboard.press("Enter"); a.wait_for_selector(".asked"); check("asking works from other pages", "Madurai" in a.inner_text(".asked")); a.click("nav button:has-text('Pipeline')"); a.fill("header input", "lakshmi"); a.wait_for_timeout(200); a.keyboard.press("Enter"); a.wait_for_selector("#p-contacts"); check("and Enter on a name still opens the company", True); a.click("nav button.companies"); a.wait_for_selector(".count")
    # ---- the filter by itself
    a.click(".chips button:has-text('Clear all')"); check("clear all clears the question", not a.locator(".asked").count() and n() == all_ and a.input_value("header input") == ""); a.get_by_label("What they do", exact=True).fill("textile"); a.wait_for_timeout(200); t = n(); check("typing in the filter works", 0 < t < all_); a.locator(".means label", has_text="Apparel Brands").click(); a.wait_for_timeout(200); check("unticking a tag narrows it", n() < t and "1 off" in a.inner_text(".chips"), n()); snap("i-filter")
    a.get_by_label("What they do", exact=True).fill("te"); a.wait_for_timeout(150); check("two letters do nothing yet", n() == all_); a.get_by_label("What they do", exact=True).fill("bicycle"); a.wait_for_timeout(150); check("a word not in the list is looked for as it is", n() == one(r"select count(*) from cbci.company where name ~* '\ybicycles?\y' or exists(select from unnest(sectors||subsectors) s where s ~* '\ybicycles?\y')"), n())
    a.click("nav button.insights"); a.wait_for_timeout(400); check("Insights follows it", "bicycle" in a.inner_text(".chips")); a.click("nav button.companies"); a.click(".chips button:has-text('Clear all')")
    ask("textile companies in Erode"); a.click("button:has-text('Saved views')"); a.fill("input[placeholder='Name this view']", "Ask test"); a.click("button:has-text('Save view')"); a.wait_for_timeout(500); t = n(); a.click(".chips button:has-text('Clear all')"); a.click(".tools button:has-text('Saved views')"); a.click(".views button:has-text('Ask test')"); a.wait_for_timeout(250); check("a saved view keeps it", n() == t, (n(), t)); db.execute("delete from cbci.saved_view where name='Ask test'")
    for w, h in ((1024, 768), (390, 844), (360, 700)):
        a.set_viewport_size({"width": w, "height": h}); ask("fast-growing textile companies in Tiruppur above 50 crore"); snap(f"i{w}"); fits = a.evaluate("document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll('.asked *, header *')].every(e => e.getBoundingClientRect().right <= innerWidth + 1)"); check(f"fits at {w}", fits); a.fill("header input", "hospitals in Madurai above 10 crore"); a.wait_for_timeout(200); snap(f"i{w}-ask")
    br.close()
print("ALL PASSED" if not bad else f"{len(bad)} FAILED: {bad}"); sys.exit(bool(bad))
