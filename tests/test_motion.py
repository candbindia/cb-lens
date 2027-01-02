"""The motion between pages: the right way, only when the page changes, and never in the way.
Needs the app on http://localhost:8000.  python tests/test_motion.py"""
import sys
from playwright.sync_api import sync_playwright
B, bad = "http://localhost:8000", []
def check(name, ok, info=""):
    print("PASS" if ok else "FAIL", name, "" if ok else info); ok or bad.append(name)
# writes down every page motion the app starts
SPY = "window.__m=[];const f=Element.prototype.animate;Element.prototype.animate=function(k,o){if(this.tagName==='MAIN')__m.push([k[0].transform,o.duration]);return f.call(this,k,o)}"
def page(br, **k):
    a = br.new_context(viewport={"width": 1366, "height": 768}, **k).new_page(); a.add_init_script(SPY); a.on("pageerror", lambda e: check("no errors on the page", False, e)); a.goto(B)
    a.fill("input[type=email]", "admin@cbci.test"); a.fill("input[type=password]", "local-test-admin"); a.keyboard.press("Enter"); a.wait_for_selector(".count", timeout=60000); a.wait_for_timeout(300); return a
RIGHT, LEFT, RISE = "translateX(28px)", "translateX(-28px)", "translateY(10px)"
with sync_playwright() as p:
    br = p.chromium.launch(); a = page(br)
    def moves(do, wait=350): a.evaluate("__m.length=0"); do(); a.wait_for_timeout(wait); return [x[0] for x in a.evaluate("__m")]
    first = lambda: a.click(".table button.name >> nth=0") if a.locator(".table button.name").count() else a.click(".table >> text=REDINGTON LIMITED")
    check("nothing moves on opening the app", a.evaluate("__m.length") == 0)
    got = moves(first); check("a company comes from the right", got == [RIGHT], got)
    got = moves(lambda: a.keyboard.press("Escape")); check("Esc goes back from the left", got == [LEFT], got)
    got = moves(lambda: a.go_forward()); check("the browser's forward", got == [RIGHT], got); got = moves(lambda: a.go_back()); check("the browser's back", got == [LEFT], got)
    for name, want in (("insights", RISE), ("pipeline", RISE), ("listed", RISE), ("play", RISE), ("admin", RISE), ("companies", RISE)): got = moves(lambda: a.click(f"nav button.{name}")); check(f"menu: {name} rises", got == [want], got)
    got = moves(lambda: (a.click(".quick button >> nth=1"), a.fill("header input", "textile in Erode"), a.keyboard.press("Enter"), a.click(".chips button:has-text('Clear all')"))); check("filters, typing and asking don't move the page", got == [], got)
    got = moves(lambda: a.click("nav button.companies")); check("pressing the page you are on doesn't either", got == [], got)
    a.click("nav button.admin"); a.wait_for_timeout(300); got = moves(lambda: a.click("main >> text=Differences >> nth=0")); check("tabs inside a page don't move", got == [], got)
    # never in the way
    a.click("nav button.pipeline"); a.click("nav button.companies"); a.click(".quick button >> nth=2"); check("a click works during the motion", a.locator(".quick button >> nth=2").get_attribute("class") is not None and a.locator(".chips .chip, .quick .on, .quick [aria-pressed=true]").count() > 0)
    for w in (1366, 390):
        a.set_viewport_size({"width": w, "height": 800}); a.wait_for_timeout(300); first(); wide = [a.evaluate("[document.documentElement.scrollWidth - innerWidth, document.querySelector('.side').scrollLeft]") for _ in range(6)]; check(f"no sideways scroll during it at {w}", all(x[0] <= 0 and x[1] == 0 for x in wide), wide); a.keyboard.press("Escape"); a.wait_for_timeout(350)
    a.set_viewport_size({"width": 1366, "height": 768}); [a.click(f"nav button.{n}") for n in ("insights", "pipeline", "play", "listed", "companies") * 3]; a.wait_for_timeout(400)
    check("fast clicking ends clean", a.evaluate("(m => m.getAnimations().length === 0 && getComputedStyle(m).opacity === '1' && getComputedStyle(m).transform === 'none')(document.querySelector('main'))") and a.locator(".table").is_visible())
    still = page(br, reduced_motion="reduce"); still.click("nav button.pipeline"); still.click("nav button.companies"); still.wait_for_timeout(200); check("off for people who turned animations off", still.evaluate("__m.length") == 0); br.close()
print("ALL PASSED" if not bad else f"{len(bad)} FAILED: {bad}"); sys.exit(bool(bad))
