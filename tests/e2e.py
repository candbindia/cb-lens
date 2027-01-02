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
    return int(page.locator(".count b, .stats b").first.inner_text().replace(",", ""))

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
    a.click(".tools button:has-text('Export')")
    with a.expect_download() as d: a.click("button:has-text('Download Excel file')")
    d.value.save_as("/tmp/s/export.xlsx"); ws = load_workbook("/tmp/s/export.xlsx", read_only=True).active
    check("export row count", sum(1 for _ in ws.iter_rows()) - 1 == got)
    # a saved view comes back with the same filters
    a.click("button:has-text('Saved views')"); a.fill("input[placeholder='Name this view']", "Test view"); a.click(".pop button:has-text('Save view')"); a.wait_for_timeout(700)
    a.click("button:has-text('Clear all filters')"); check("Clear all filters", count(a) == total); a.click("button:has-text('Saved views')")
    a.click(".view button:has-text('Test view')"); check("saved view restores", count(a) == got); a.click("button:has-text('Saved views')")
    a.once("dialog", lambda d: d.accept()); a.click("button[aria-label='Delete Test view']"); a.wait_for_timeout(600); check("saved view deleted", a.locator(".view").count() == 0); a.keyboard.press("Escape")
    # a team column added by the member reaches the admin
    m.click("button:has-text('Columns')"); m.fill("input[placeholder^='Column name']", "Lead status")
    m.select_option("select[aria-label='Column type']", "dropdown"); m.fill("input[placeholder^='Options']", "New, Contacted, Interested, Dropped")
    m.click("button:has-text('Add column')"); m.wait_for_timeout(800); m.keyboard.press("Escape")
    a.wait_for_selector(".th button:has-text('Lead status')", timeout=12000); check("new column reaches the other user", True)
    m.fill("header input", "SHANTHI GEARS"); n = count(m); check("search finds", n >= 1, n)
    name = m.locator(".body button.name .nm > span").first.inner_text()
    m.locator(".body .tr").first.locator("button.editable").click(); m.locator(".body select").select_option("Contacted"); m.wait_for_timeout(800)
    check("cell shows saved value", "Contacted" in m.locator(".body .tr").first.inner_text())
    a.click(".chips button:has-text('Clear all')"); a.fill("header input", "SHANTHI GEARS"); a.wait_for_timeout(6500)
    check("edit reaches the other user", "Contacted" in a.locator(".body").inner_text())
    a.locator("aside section", has_text="Lead status").first.locator("button.head").click()
    a.get_by_role("checkbox", name="Contacted").check(); check("filter on team column", count(a) == 1)
    # two people edit the same company
    a.click(".chips button:has-text('Clear all')"); a.fill("header input", name); count(a)
    for page in (a, m): page.locator(".body button.name").first.click(); page.wait_for_selector(".figs"); page.click(".acts button:has-text('Edit')")
    was = a.get_by_label("City", exact=True).input_value()
    a.get_by_label("City", exact=True).fill("Admin City"); m.get_by_label("City", exact=True).fill("Member City"); m.get_by_label("PIN code", exact=True).fill("600001")
    check("changed field says what it was", f"Was {was or 'blank'}" in a.locator("label.changed").inner_text())
    a.click(".acts button:has-text('Save 1 change')"); a.wait_for_selector("#p-contacts")
    m.locator(".acts .btn.primary").click(); m.wait_for_selector(".note")
    check("second saver is warned and keeps their typing", "City is now Admin City" in m.inner_text(".note") and m.get_by_label("City", exact=True).input_value() == "Member City", m.inner_text(".note"))
    m.click("nav button:has-text('Pipeline')"); m.wait_for_timeout(300); check("leaving with unsaved changes asks first", m.locator(".note").count() == 1)
    m.click(".acts button:has-text('Cancel')"); m.wait_for_selector("#p-contacts"); check("first edit kept", "Admin City" in m.inner_text("#p-contacts"))
    a.wait_for_timeout(500); check("history recorded", "Admin City" in a.inner_text("#p-history"))
    a.locator("#p-history tbody tr").first.locator("button:has-text('Undo')").click(); a.wait_for_timeout(1200)
    check("undo works", "Admin City" not in a.inner_text("#p-contacts")); check("peers shown", a.locator("#p-peers tbody tr").count() > 1)
    a.get_by_label("Lead status", exact=True).select_option("Interested"); a.click("button:has-text('Save notes')"); a.wait_for_timeout(900); check("team note saved on the company page", "Interested" in a.inner_text("#p-history"))
    # crores typed, rupees stored; then three-year figures for a company outside the CODISSIA file
    a.click("nav button:has-text('Companies')"); a.click(".chips button:has-text('Clear all')"); a.click(".quick button:has-text('Mainboard-scale')"); count(a)
    a.locator(".body button.name").nth(3).click(); a.wait_for_selector(".figs"); a.click(".acts button:has-text('Edit')"); a.wait_for_selector(".fig")
    a.get_by_label("Employees", exact=True).fill("1,234"); a.get_by_label("Net profit", exact=True).fill("12.5")
    for y in (2024, 2025, 2026):
        for metric, v in (("Revenue", 200), ("EBITDA", 30), ("Profit after tax", 12), ("Net worth", 50), ("Net tangible assets", 40), ("Total debt", 10)): a.get_by_label(f"{metric} FY{y}", exact=True).fill(str(v + y - 2024))
    a.locator(".acts .btn.primary").click(); a.wait_for_selector(".ask"); check("a new figure asks for its year", "still the FY" in a.inner_text(".ask"), a.inner_text(".ask")[:60]); a.click(".ask button:has-text('Yes, still')")
    a.wait_for_selector(".verdict", timeout=8000); text = a.inner_text(".page")
    check("three-year figures give a verdict", "Mainboard" in a.inner_text(".verdict"), a.inner_text(".verdict")); check("crores saved correctly", "₹12.5 Cr" in a.inner_text(".figs") and "1,234" in a.inner_text(".figs"))
    check("no unsaved state left", not a.evaluate("() => document.querySelector('.acts').innerText.includes('Save')"))
    a.keyboard.press("Escape"); a.wait_for_selector(".count"); check("Esc goes back to the same list", "Mainboard-scale" in a.inner_text(".chips"))
    a.click(".chips button:has-text('Clear all')")
    # charts follow the same filters, and a click on a mark sets one
    a.locator(".scroll").evaluate("e => e.scrollTop = 4600"); a.wait_for_timeout(200)
    a.click("nav button:has-text('Insights')"); a.wait_for_selector(".plot"); a.screenshot(path="/tmp/s/charts.png")
    check("filters stay beside the charts", a.get_by_role("checkbox", name="Coimbatore").first.is_visible())
    a.click(".tools .btn.primary"); a.wait_for_timeout(300); check("list comes back where it was", a.locator(".scroll").evaluate("e => e.scrollTop") == 4600)
    a.click("nav button:has-text('Insights')"); a.wait_for_selector(".plot")
    a.locator(".box", has_text="Top districts").locator("button.line").first.click(); check("chart click filters", 24000 < count(a) < 25000 and a.get_by_role("checkbox", name="Coimbatore").first.is_checked())
    a.locator(".plot button[aria-label^='2021']").click(); n21 = count(a); check("year click filters", 0 < n21 < 24000 and "2021" in a.inner_text(".chips"), n21)
    a.go_back(); a.wait_for_selector(".body .tr"); check("browser Back returns to the list", True); check("list and charts share filters", count(a) == n21)
    a.click(".chips button:has-text('Clear all')")
    # the sidebar remembers how it was left, and the footer tells when the app can't be reached
    a.click(".fold"); was = a.locator("nav.wide").count(); a.reload(); a.wait_for_selector(".count"); check("sidebar choice is remembered", a.locator("nav.wide").count() == was, was); a.click(".fold")
    check("footer says up to date", "Up to date" in a.inner_text("footer")); a.context.set_offline(True)
    a.wait_for_selector("footer.slow", timeout=15000); a.wait_for_selector("footer.off", timeout=25000); a.screenshot(path="/tmp/s/offline.png")
    a.context.set_offline(False); a.wait_for_selector("footer.live", timeout=15000); check("footer recovers after a lost connection", True)
    check("member sees no review link or Admin items", m.locator(".review").count() == 0 and m.locator("nav .admin").count() == 0)
    a.click(".me button"); a.click("button:has-text('IPO rules')"); a.wait_for_selector("#a-rules"); check("user menu opens the right part of Admin", "IPO rules" in a.inner_text("#a-rules h1"))
    # IPO
    a.click("nav button:has-text('Pipeline')"); a.wait_for_selector("tbody tr button")
    tiles = " ".join(a.inner_text(".tabs").split())
    check("IPO tallies match workbook, plus the one added", all(x in tiles for x in ["Mainboard 39", "BSE SME 79", "NSE Emerge 17", "Not eligible 10"]), tiles)
    a.click(".tabs button:has-text('Not eligible')"); check("route tab filters", a.locator("tbody tr").count() == 10)
    check("every company that fits no route shows a failed check", all(a.locator("tbody tr").nth(i).locator(".mno").count() for i in range(10)))
    with a.expect_download() as d: a.click("button:has-text('Export 10')")
    import openpyxl; x = list(openpyxl.load_workbook(open(d.value.path(), "rb")).active.values); check("pipeline export has the rows shown", len(x) == 11 and all(r[4] == "Not Eligible" for r in x[1:]), len(x))
    a.click(".tabs button:has-text('All')")
    a.click("nav .listed"); a.wait_for_selector(".cols button, .empty")
    if a.locator(".cols button").count():   # a database without the IPO file shows the empty page
        a.locator(".cols button[aria-label^='2025']").click(); check("year bar filters listings, other years stay", a.locator(".cols button").count() > 15 and a.locator(".chips").inner_text().startswith("2025")); a.click(".chips .link")
    a.click("nav .pipeline"); a.wait_for_selector("tbody tr button")
    a.fill("input[placeholder='Find a company']", "Janatics"); a.wait_for_timeout(300)
    a.locator("tbody tr button").first.click(); a.wait_for_selector(".verdict"); before = a.inner_text(".verdict")
    a.click(".acts button:has-text('Edit')")
    for y in (2026, 2025, 2024): a.get_by_label(f"EBITDA FY{y}").fill("10")
    a.locator(".acts .btn.primary").click(); a.wait_for_selector(".verdict"); a.wait_for_timeout(500); after = a.inner_text(".verdict")
    check("verdict recalculates on edit", "Mainboard" in before and "BSE SME" in after, f"{before!r} -> {after!r}")
    for _ in range(3): a.locator("#p-history tbody tr", has_text="EBITDA").nth(_ and 0).locator("button").click(); a.wait_for_timeout(900)
    a.screenshot(path="/tmp/s/ipo_profile.png")
    # admin: allow export for member
    a.click("nav button:has-text('Admin')"); a.click("nav button:has-text('People')"); a.wait_for_selector("#a-people .list")
    a.get_by_label("Export for member@cbci.test").check(); a.wait_for_timeout(800); a.screenshot(path="/tmp/s/admin.png")
    m.reload(); m.wait_for_selector("nav"); m.click("nav button:has-text('Companies')")
    check("export switched on for member", m.locator("button:has-text('Export')").is_enabled())
    a.get_by_label("Export for member@cbci.test").uncheck(); a.wait_for_timeout(500)
    check("no script errors", not a.errors and not m.errors, a.errors + m.errors)
    # sign out wipes the stored list
    m.click("header button:has-text('Test Member')"); m.click("button:has-text('Sign out')"); m.wait_for_selector("input[type=password]"); m.wait_for_timeout(500)
    n = m.evaluate("() => new Promise(ok => { const r = indexedDB.open('cbci'); r.onsuccess = () => { const q = r.result.transaction('kv').objectStore('kv').count(); q.onsuccess = () => ok(q.result) } })")
    check("sign out clears the browser copy", n == 0, n)
    b.close()
print("FAILED:" if fails else "ALL PASSED", fails if fails else "")
