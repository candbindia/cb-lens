"""Saved views, column types, thresholds, column admin, speed. Needs the server on :8000 with local test logins."""
import time
from playwright.sync_api import sync_playwright
fails = 0
def check(name, ok, info=""):
    global fails
    print(("PASS " if ok else "FAIL ") + name, info); fails += not ok
with sync_playwright() as p:
    b = p.chromium.launch()
    def sign_in(email, pw, ctx=None):
        page = (ctx or b.new_context(viewport={"width": 1366, "height": 768})).new_page()
        page.errors = []; page.on("pageerror", lambda e: page.errors.append(str(e)))
        page.on("dialog", lambda d: d.accept())
        page.goto("http://127.0.0.1:8000")
        page.fill("input[type=email]", email); page.fill("input[type=password]", pw); page.click("button:has-text('Sign in')")
        page.wait_for_selector("nav"); return page
    a = sign_in("admin@cbci.test", "local-test-admin"); m = sign_in("member@cbci.test", "local-test-member")
    a.click("nav button:has-text('Companies')")
    def add(label, kind):
        a.click("button:has-text('Columns')"); a.fill("input[placeholder^='Column name']", label)
        a.select_option("select[aria-label='Column type']", kind); a.click("button:has-text('Add column')"); a.wait_for_timeout(1000); a.keyboard.press('Escape')
    add("Score", "number"); add("Next call", "date"); add("Remarks", "notes")
    a.fill("header input", "SHANTHI GEARS"); a.wait_for_timeout(400)
    cells = a.locator(".body .tr").first.locator("button.editable")
    check("number and date columns show, notes stays on profile", cells.count() == 2, cells.count())
    cells.nth(0).click(); a.locator(".body input[type=number]").fill("42"); a.keyboard.press("Enter"); a.wait_for_timeout(900)
    cells.nth(1).click(); a.locator(".body input[type=date]").fill("2027-01-15"); a.keyboard.press("Enter"); a.wait_for_timeout(900)
    row = a.locator(".body .tr").first.inner_text(); check("number and date saved from the table", "42" in row and "2027-01-15" in row)
    a.locator(".body button.name").first.click(); a.wait_for_selector("#p-notes textarea")
    a.get_by_label("Remarks").fill("met the MD\nsecond line"); a.click("button:has-text('Save notes')"); a.wait_for_timeout(1000)
    check("long notes saved on the company page", "second line" in a.inner_text("#p-history"))
    a.keyboard.press("Escape"); a.wait_for_selector(".count"); a.fill("header input", "")
    a.get_by_label("Score from").fill("40"); a.wait_for_timeout(400); check("number column range filter", a.inner_text(".count b") == "1")
    a.click("button:has-text('Saved views')"); a.fill("input[placeholder='Name this view']", "Scored"); a.check("text=Share with the team"); a.click(".pop button:has-text('Save view')"); a.wait_for_timeout(700)
    m.reload(); m.wait_for_selector("nav"); m.click("nav button:has-text('Companies')"); m.click("button:has-text('Saved views')"); m.click(".view button:has-text('Scored')"); m.wait_for_timeout(500)
    a.keyboard.press("Escape"); a.click(".chips button:has-text('Clear all')")
    check("shared view opens for a colleague", m.inner_text(".count b") == "1")
    a.click("nav button:has-text('Admin')"); a.click("nav button:has-text('Team columns')"); a.locator(".tr button:has-text('Edit')").first.click()
    f = a.locator("input[aria-label='Column name']").first; f.fill("Fit score"); a.click(".edit button:has-text('Save')"); a.wait_for_timeout(1000)
    m.wait_for_timeout(6000); check("rename reaches colleague", "Fit score" in m.inner_text(".th"))
    a.locator(".tr", has_text="Date").locator("button:has-text('Delete')").click(); a.click("button:has-text('Delete column')"); a.wait_for_timeout(1000)
    m.wait_for_timeout(6000); check("removed column disappears", "Next call" not in m.inner_text(".th"))
    a.click("nav button:has-text('IPO rules')"); cap = a.get_by_label("Mainboard: 3-year average EBITDA")
    def mainboard():
        a.click("nav button:has-text('Companies')"); a.wait_for_timeout(1500); a.click(".quick button:has-text('Mainboard-scale')"); t = a.inner_text(".count b"); a.click(".quick button:has-text('All')"); a.click("nav button:has-text('Admin')"); return t
    before = mainboard(); cap.fill("100"); a.click("button:has-text('Save rules')"); a.wait_for_timeout(5000); after = mainboard()
    check("threshold change re-screens companies", before != after, (before, after))
    cap.wait_for(); cap.fill("15"); a.click("button:has-text('Save rules')"); a.wait_for_timeout(4000)
    # repeat visit and scrolling
    t = time.time(); a.reload(); a.wait_for_selector("nav"); print("repeat visit, ready in", round(time.time() - t, 2), "s")
    a.click("nav button:has-text('Companies')"); a.wait_for_selector(".body .tr")
    ms = a.evaluate("""async () => { const box = document.querySelector('.scroll'), out = []
      for (let k = 1; k <= 30; k++) { const t = performance.now(); box.scrollTop = k * 36000; await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); out.push(performance.now() - t) }
      out.sort((a, b) => a - b); return [out[15], out[28], document.querySelectorAll('.body .tr').length] }""")
    print("scroll jump median/95th ms, rows drawn:", ms)
    for label in ["District", "Revenue", "Sector", "Company"]:
        t = a.evaluate("""async l => { const h = [...document.querySelectorAll('.th button')].find(b => b.textContent.startsWith(l)); const t = performance.now(); h.click(); await new Promise(r => requestAnimationFrame(() => setTimeout(r))); return performance.now() - t }""", label)
        print("sort by", label, round(t), "ms")
    a.set_viewport_size({"width": 1366, "height": 768}); a.screenshot(path="/tmp/s/narrow.png")
    a.click("nav button:has-text('Insights')"); a.wait_for_selector(".plot")
    t = a.evaluate("""async () => { const t = performance.now(); document.querySelector('.charts button.line').click(); await new Promise(r => requestAnimationFrame(() => setTimeout(r))); return performance.now() - t }""")
    print("chart click to redraw", round(t), "ms")
    check("no script errors", not a.errors and not m.errors, a.errors + m.errors)
    b.close()
print("FAILED" if fails else "ALL PASSED")
