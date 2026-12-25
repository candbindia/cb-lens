"""End-to-end check in a real browser with two people. Needs the server on :8000 with local test logins."""
import sys, time, io, json, urllib.request
from playwright.sync_api import sync_playwright
from openpyxl import load_workbook
BASE = "http://127.0.0.1:8000"
fails = []
def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name, info)
    if not ok: fails.append(name)

def sign_in(browser, who, pw):
    page = browser.new_page(viewport={"width": 1440, "height": 860}, accept_downloads=True)
    page.errors = []
    page.on("pageerror", lambda e: page.errors.append(str(e)))
    page.goto(BASE)
    page.fill("input[type=email]", who); page.fill("input[type=password]", pw); page.click("button:has-text('Sign in')")
    page.wait_for_selector("nav", timeout=60000)
    return page

def count(page):
    page.wait_for_timeout(250)
    return int(page.inner_text(".count b").replace(",", ""))

with sync_playwright() as p:
    b = p.chromium.launch()
    t = time.time(); a = sign_in(b, "admin@cbci.test", "local-test-admin"); print("first load s", round(time.time() - t, 1))
    a.screenshot(path="/tmp/s/home.png")
    m = sign_in(b, "member@cbci.test", "local-test-member")
    check("member has no Admin menu", m.locator("nav button:has-text('Admin')").count() == 0)
    for page in (a, m): page.click("nav button:has-text('Companies')")
    total = count(a); check("all companies listed", total == 76688, total)
    a.get_by_role("checkbox", name="Coimbatore").first.check()
    a.locator("aside section", has_text="Status").first.locator("button.head").click()
    a.get_by_role("checkbox", name="Active").first.check()
    a.get_by_label("Revenue (₹ Cr) from").fill("10")
    got = count(a); print("Coimbatore active rev>=10", got, a.get_attribute('.count','data-ms'))
    open("/tmp/s/ui_count", "w").write(str(got))
    a.screenshot(path="/tmp/s/list.png")
    check("member cannot export", m.locator("button:has-text('Export')").is_disabled())
    with a.expect_download() as d: a.click("button:has-text('Export to Excel')")
    d.value.save_as("/tmp/s/export.xlsx"); ws = load_workbook("/tmp/s/export.xlsx", read_only=True).active
    check("export row count", sum(1 for _ in ws.iter_rows()) - 1 == got)
    # team column added by member, seen by admin
    m.click("button:has-text('Columns')"); m.fill("input[placeholder^='Column name']", "Lead status")
    m.select_option("select[aria-label='Column type']", "dropdown"); m.fill("input[placeholder^='Options']", "New, Contacted, Interested, Dropped")
    m.click("button:has-text('Add column')"); m.wait_for_timeout(800); m.click("button:has-text('Columns')")
    a.wait_for_selector(".th button:has-text('Lead status')", timeout=12000); check("new column reaches the other user", True)
    # edit in the table, other user sees it
    m.fill("header input", "SHANTHI GEARS"); n = count(m); check("search finds", n >= 1, n)
    name = m.locator(".body button.name span").first.inner_text()
    m.locator(".body .tr").first.locator("button.editable").click(); m.locator(".body select").select_option("Contacted"); m.wait_for_timeout(800)
    check("cell shows saved value", "Contacted" in m.locator(".body .tr").first.inner_text())
    a.click("button:has-text('Clear all')"); a.fill("header input", "SHANTHI GEARS"); a.wait_for_timeout(6500)
    check("edit reaches the other user", "Contacted" in a.locator(".body").inner_text())
    a.locator("aside section", has_text="Lead status").first.locator("button.head").click()
    a.get_by_role("checkbox", name="Contacted").check(); check("filter on team column", count(a) == 1)
    # profile edit, conflict, history, undo
    a.click("button:has-text('Clear all')"); a.fill("header input", name); count(a)
    for page in (a, m):
        page.locator(".body button.name").first.click(); page.wait_for_selector("aside .tabs")
    a.click("button:has-text('Edit')"); m.click("button:has-text('Edit')")
    a.get_by_label("City", exact=True).fill("Admin City"); m.get_by_label("City", exact=True).fill("Member City")
    a.click("button:has-text('Save changes')"); a.wait_for_timeout(800)
    m.click("button:has-text('Save changes')"); m.wait_for_timeout(1200)
    check("second saver is warned", "Someone else changed" in m.inner_text(".toast"))
    where = m.locator("aside details", has_text="Location and contact"); where.locator("summary").click()
    check("first edit kept", "Admin City" in where.inner_text())
    a.click("aside .tabs button:has-text('History')"); check("history recorded", "Admin City" in a.inner_text("aside table"))
    a.locator("aside table tbody tr").first.locator("button:has-text('Undo')").click(); a.wait_for_timeout(1000)
    a.click("aside .tabs button:has-text('Overview')"); a.locator("aside details", has_text="Location and contact").locator("summary").click(); shown = a.locator("aside details", has_text="Location and contact").inner_text()
    check("undo works", "City" in shown and "Admin City" not in shown)
    a.screenshot(path="/tmp/s/profile.png")
    a.click("aside .tabs button:has-text('Peers')"); a.wait_for_timeout(500); check("peers shown", a.locator("aside table tbody tr").count() > 0); a.screenshot(path="/tmp/s/peers.png")
    a.keyboard.press("Escape"); m.keyboard.press("Escape")
    # insights
    a.click("nav button:has-text('Insights')"); a.wait_for_selector(".heat"); a.screenshot(path="/tmp/s/insights.png", full_page=True)
    a.fill("header input", ""); a.wait_for_timeout(500)
    a.locator(".card", has_text="Top districts").locator("button.line").first.click(); a.wait_for_timeout(400)
    check("chart click filters", "24,9" in a.inner_text(".strip"), a.inner_text(".strip").replace("\n", " ")[:60]); a.screenshot(path="/tmp/s/insights2.png")
    a.locator("main").evaluate("e => e.scrollTop = e.scrollHeight"); a.screenshot(path="/tmp/s/insights3.png")
    # IPO
    a.click("nav button:has-text('IPO')"); a.wait_for_selector("tbody tr button"); a.screenshot(path="/tmp/s/ipo.png")
    tiles = a.inner_text(".tiles").replace("\n", " ")
    check("IPO tallies match workbook", all(x in tiles for x in ["38 Mainboard", "79 BSE SME", "17 NSE Emerge", "10 Not Eligible"]), tiles)
    a.fill("input[placeholder='Find a company']", "Janatics"); a.wait_for_timeout(300)
    a.locator("tbody tr button").first.click(); a.wait_for_selector(".verdict")
    before = a.inner_text(".verdict")
    for y in (2026, 2025, 2024):
        box = a.get_by_label(f"EBITDA FY{y}"); box.fill("10"); box.press("Tab"); a.wait_for_timeout(900)
    after = a.inner_text(".verdict")
    check("verdict recalculates on edit", "Mainboard" in before and "BSE SME" in after, f"{before!r} -> {after!r}")
    a.screenshot(path="/tmp/s/ipo_profile.png")
    a.click("aside .tabs button:has-text('History')")
    for _ in range(3):
        rows = a.locator("aside table tbody tr"); n0 = rows.count()
        rows.nth(2 - _ if False else 0).locator("button:has-text('Undo')").click(); a.wait_for_timeout(900); break
    a.keyboard.press("Escape")
    # admin: allow export for member
    a.click("nav button:has-text('Admin')"); a.wait_for_selector("table")
    a.get_by_label("Export for member@cbci.test").check(); a.wait_for_timeout(800); a.screenshot(path="/tmp/s/admin.png")
    m.reload(); m.wait_for_selector("nav"); m.click("nav button:has-text('Companies')")
    check("export switched on for member", m.locator("button:has-text('Export')").is_enabled())
    a.get_by_label("Export for member@cbci.test").uncheck(); a.wait_for_timeout(500)
    check("no script errors", not a.errors and not m.errors, a.errors + m.errors)
    # sign out wipes the stored list
    m.click("header button:has-text('Sign out')"); m.wait_for_selector("input[type=password]"); m.wait_for_timeout(500)
    n = m.evaluate("() => new Promise(ok => { const r = indexedDB.open('cbci'); r.onsuccess = () => { const q = r.result.transaction('kv').objectStore('kv').count(); q.onsuccess = () => ok(q.result) } })")
    check("sign out clears the browser copy", n == 0, n)
    b.close()
print("FAILED:" if fails else "ALL PASSED", fails if fails else "")
