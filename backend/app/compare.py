"""The sector comparison page: one company against the active companies that share its sector or sub-sector."""
import datetime as dt, math

WEAK_TAGS = {"Foundations", "Nonprofits"}   # tags that say little about what a company does
FEW = 5                                     # below this many figures, no median or chart
BINS = 20

# label, how it is shown, the value from a row (None when there is no figure)
def _margin(col):
    return lambda r: r[col] / r["revenue"] if r[col] is not None and r["revenue"] and r["revenue"] > 0 else None


MEASURES = [
    ("Revenue", "money", lambda r: r["revenue"] if r["revenue"] and r["revenue"] > 0 else None),
    ("Net profit", "money", lambda r: r["profit"]),
    ("Profit margin", "pct", _margin("profit")),
    ("EBITDA margin", "pct", _margin("ebitda")),
    ("Employees", "count", lambda r: r["employees"] or None),
    ("Age in years", "num", lambda r: round((dt.date.today() - r["inc"]).days / 365.25, 1) if r["inc"] else None),
    ("Equity raised", "money", lambda r: r["equity"]),
]


def quantile(xs, q):
    i = (len(xs) - 1) * q
    lo = int(i)
    return xs[lo] + (xs[min(lo + 1, len(xs) - 1)] - xs[lo]) * (i - lo)


def spread(values, mine, kind):
    """Bars for a chart. Money and headcount are very lopsided, so their bars widen as figures grow (an asinh scale)."""
    unit = {"money": 1e5, "count": 1}.get(kind)
    there = (lambda x: math.asinh(x / unit)) if unit else (lambda x: x)
    back = (lambda y: math.sinh(y) * unit) if unit else (lambda y: y)
    # a few extremes must not flatten the rest; margins have far wilder ones, such as -2,000%
    cut = 0.1 if kind == "pct" else 0.02
    low, high = quantile(values, cut), quantile(values, 1 - cut)
    a, b = there(low), there(high)
    if b <= a:
        return None
    place = lambda x: min(BINS - 1, max(0, int((there(x) - a) / (b - a) * BINS)))
    bars = [0] * BINS
    for x in values:
        bars[place(x)] += 1
    edges = [back(a + (b - a) * i / BINS) for i in range(BINS + 1)]
    # the same scale as positions from 0 to 1, for the strip on the company page
    spot = lambda x: round(min(1, max(0, (there(x) - a) / (b - a))), 4)
    return {"bars": bars, "edges": edges, "mine": None if mine is None else place(mine),
            "median": place(quantile(values, 0.5)),
            "strip": {"low": spot(quantile(values, 0.25)), "mid": spot(quantile(values, 0.5)), "high": spot(quantile(values, 0.75)),
                      "mine": None if mine is None else spot(mine)}}


def build(c, r, by=None, tag=None, district=False, similar=False):
    options = {"sub": r["subsectors"], "sector": r["sectors"]}
    by = by if options.get(by) else next((k for k in ("sector", "sub") if options[k]), None)
    base = {"id": r["id"], "name": r["name"], "cin": r["cin"], "district": r["district"], "options": options}
    if not by:
        return {**base, "by": None}
    if tag not in options[by]:
        tag = next((t for t in options[by] if t not in WEAK_TAGS), options[by][0])
    col = "subsectors" if by == "sub" else "sectors"
    rev = r["revenue"] if r["revenue"] and r["revenue"] > 0 else None
    where, args = f"{col} @> array[%s] and status='Active' and id<>%s", [tag, r["id"]]
    if district and r["district"]:
        where += " and district=%s"
        args.append(r["district"])
    if similar and rev:
        where += " and revenue between %s and %s"
        args += [rev / 2, rev * 2]
    peers = c.execute(f"select id,name,district,revenue,profit,ebitda,employees,inc,equity from cbci.company where {where}", args).fetchall()

    measures = []
    for label, kind, get in MEASURES:
        mine = get(r)
        values = sorted(v for v in map(get, peers) if v is not None)
        m = {"label": label, "kind": kind, "mine": mine, "n": len(values)}
        if len(values) >= FEW:
            m["median"] = quantile(values, 0.5)
            m["low"], m["high"] = quantile(values, 0.25), quantile(values, 0.75)
            m["beats"] = None if mine is None else sum(v < mine for v in values) / len(values)
            m["chart"] = spread(values, mine, kind)
        measures.append(m)

    size = MEASURES[0][2]
    with_rev = [p for p in peers if size(p)]
    with_rev.sort(key=(lambda p: abs(math.log(p["revenue"] / rev)) + (0 if p["district"] == r["district"] else 0.7)) if rev
                  else (lambda p: -p["revenue"]))
    column = lambda row: {"id": row["id"], "name": row["name"], "district": row["district"],
                          "values": [get(row) for _, _, get in MEASURES]}
    return {**base, "by": by, "tag": tag, "companies": len(peers), "has_revenue": bool(rev),
            "measures": measures, "close": [column(p) for p in with_rev[:5]], "mine": column(r)}


def versus(a, b):
    """Two companies, the same measures for each. Paid-up capital comes last: only this page shows it."""
    both = MEASURES + [("Paid-up capital", "money", lambda r: r["cap"])]
    one = lambda r: {"id": r["id"], "name": r["name"], "district": r["district"], "status": r["status"],
                     "sectors": r["sectors"], "cap": r["cap"], "values": [get(r) for _, _, get in both]}
    return {"mine": one(a), "other": one(b), "measures": [{"label": l, "kind": k} for l, k, _ in both]}
