"""IPO screen. Mirrors the formulas in the team's CODISSIA workbook (amounts in ₹ Crores; years newest first)."""

DEFAULTS = {"mb_avg_ebitda": 15, "mb_networth": 1, "mb_nta": 3, "bse_networth": 1, "bse_nta": 3,
            "bse_leverage": 3, "sme_ebitda": 1, "sme_capital_cap": 25}
METRICS = ["revenue", "ebitda", "pat", "networth", "nta", "debt"]
YEARS = ["FY2026", "FY2025", "FY2024"]
MB, BSE, NSE = "Mainboard – Profitability Route", "BSE SME", "NSE Emerge (SME)"


def _v(fin, m):
    a = list(fin.get(m) or [])
    return (a + [None, None, None])[:3]


def _n(xs):
    return sum(x is not None for x in xs)


def evaluate(fin, entered=None, capital_cr=None, t=None):
    t = {**DEFAULTS, **(t or {})}
    e, nw, nta, debt = (_v(fin, m) for m in ("ebitda", "networth", "nta", "debt"))
    if entered is None:
        entered = any(_n(_v(fin, m)) for m in METRICS)
    if not entered:
        return {"verdict": "", "status": "", "capital": "", "routes": []}
    lev = debt[0] / nw[0] if debt[0] is not None and nw[0] is not None and nw[0] > 0 else None
    full = _n(e) == 3
    big = sum(x is not None and x >= t["sme_ebitda"] for x in e) >= 2
    routes = {
        MB: [("EBITDA for all three years", full),
             ("Profit at EBITDA level every year", full and min(e) > 0),
             (f"3-year average EBITDA at least ₹{t['mb_avg_ebitda']} Cr", full and sum(e) / 3 >= t["mb_avg_ebitda"]),
             (f"Net worth at least ₹{t['mb_networth']} Cr every year", _n(nw) == 3 and min(nw) >= t["mb_networth"]),
             (f"Net tangible assets at least ₹{t['mb_nta']} Cr every year (blank is let through)",
              _n(nta) == 0 or (_n(nta) == 3 and min(nta) >= t["mb_nta"]))],
        BSE: [("EBITDA for all three years", full),
              (f"Net worth at least ₹{t['bse_networth']} Cr in the last two years",
               _n(nw[:2]) == 2 and min(nw[:2]) >= t["bse_networth"]),
              ("Positive EBITDA in two of three years, including FY2026",
               sum(x is not None and x > 0 for x in e) >= 2 and e[0] is not None and e[0] > 0),
              (f"EBITDA at least ₹{t['sme_ebitda']} Cr in two of three years", big),
              (f"Net tangible assets at least ₹{t['bse_nta']} Cr (blank is let through)",
               nta[0] is None or nta[0] >= t["bse_nta"]),
              (f"Debt ÷ net worth not above {t['bse_leverage']}", lev is not None and lev <= t["bse_leverage"])],
        NSE: [("EBITDA for all three years", full),
              ("Net worth positive in FY2026", nw[0] is not None and nw[0] > 0),
              (f"EBITDA at least ₹{t['sme_ebitda']} Cr in two of three years", big)],
    }
    if _n(e) == 0:
        verdict = "Insufficient Data"
    else:
        verdict = next((r for r, checks in routes.items() if all(ok for _, ok in checks)), None)
        if verdict is None:
            verdict = "Insufficient Data" if _n(e) < 3 or nw[0] is None else "Not Eligible"
    if verdict in (MB, BSE, NSE):
        unverified = (verdict == MB and _n(nta) < 3) or (verdict == BSE and nta[0] is None)
        status = "Eligible – NTA not verified" if unverified else "Eligible"
    else:
        status = verdict
    capital = ""
    if verdict in (BSE, NSE):
        capital = "Not checked" if capital_cr is None else (
            f"Above ₹{t['sme_capital_cap']} Cr cap" if capital_cr > t["sme_capital_cap"] else "Current capital within cap")
    return {"verdict": verdict, "status": status, "capital": capital,
            "routes": [{"route": r, "checks": [{"text": x, "ok": bool(ok)} for x, ok in c]} for r, c in routes.items()]}


def marks(fin, found, capital):
    """The screen in four words per company: yes, no, "?" (not on record) or "" (this route doesn't ask).
    A company that fits no route is held against NSE Emerge, the route that asks for the least."""
    verdict = found["verdict"]
    if not verdict:
        return None
    route = verdict if verdict in (MB, BSE, NSE) else NSE
    checks = next(r["checks"] for r in found["routes"] if r["route"] == route)
    e, nw, nta = (_v(fin, m) for m in ("ebitda", "networth", "nta"))

    def mark(word, known):
        ok = all(c["ok"] for c in checks if word in c["text"])
        return ("yes" if ok else "no") if known else "?"
    years = {MB: 3, BSE: 2, NSE: 1}[route]
    return {"route": route,
            "ebitda": mark("EBITDA", _n(e) == 3),
            "networth": mark("et worth", _n(nw[:years]) == years),
            "assets": "" if route == NSE else mark("tangible", _n(nta) == 3 if route == MB else nta[0] is not None),
            "capital": "" if route == MB else "?" if capital in ("", "Not checked") else "no" if capital.startswith("Above") else "yes"}


def ratios(fin):
    """The C&B score columns, shown side by side: growth, EBITDA margin, PAT margin, debt/net worth."""
    rev, e, pat, nw, debt = (_v(fin, m) for m in ("revenue", "ebitda", "pat", "networth", "debt"))

    def div(a, b):
        return None if a is None or b is None or b == 0 else a / b
    return {"growth": [None if rev[i] is None or not rev[i + 1] else rev[i] / rev[i + 1] - 1 for i in range(2)] + [None],
            "ebitda_margin": [div(e[i], rev[i]) for i in range(3)],
            "pat_margin": [div(pat[i], rev[i]) for i in range(3)],
            "leverage": [div(debt[i], nw[i]) if nw[i] is not None and nw[i] > 0 else None for i in range(3)]}
