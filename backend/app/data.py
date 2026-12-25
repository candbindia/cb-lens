"""The compact list the browser filters. Cached and rebuilt only when enough has changed."""
import datetime as dt, gzip, json, threading
from .db import tx
from . import rules

ENC = ["district", "city", "pin", "entity_type", "status"]
TAGS = ["sectors", "subsectors"]
NUMS = ["cap", "revenue", "profit", "ebitda", "equity"]
SELECT = """select id,cin,name,inc,district,city,pin,entity_type,status,listed,sectors,subsectors,cap,revenue,profit,ebitda,equity,
                   fin_date,custom,version from cbci.company"""
_lock = threading.Lock()
_snap = None


def thresholds(c):
    r = c.execute("select value from cbci.setting where key='thresholds'").fetchone()
    return {**rules.DEFAULTS, **(r["value"] if r else {})}


def columns(c):
    return c.execute("select key,label,type,options from cbci.custom_column where not deleted order by id").fetchall()


def dataset_id(c):
    r = c.execute("select value from cbci.setting where key='dataset_id'").fetchone()
    return r["value"] if r else ""


def rough_screen(r, t, today):
    """One year of figures only, for companies with no three-year data."""
    if not (r["status"] == "Active" and r["entity_type"] in ("Private Limited Company", "Public Limited Company")
            and r["listed"] != "Yes" and r["inc"] and r["inc"].year <= today.year - 3
            and r["fin_date"] and r["fin_date"] >= dt.date(today.year - 2, 3, 31) and r["ebitda"] is not None):
        return ""
    if r["ebitda"] >= t["mb_avg_ebitda"] * 1e7:
        return "Mainboard-scale"
    if r["ebitda"] >= t["sme_ebitda"] * 1e7 and r["cap"] is not None and r["cap"] <= t["sme_capital_cap"] * 1e7:
        return "SME-scale"
    return ""


def verdicts(c, ids=None):
    t = thresholds(c)
    q = "select company_id,fin,entered from cbci.codissia where company_id is not null"
    rows = c.execute(q + (" and company_id = any(%s)" if ids is not None else "") + " order by id desc",
                     (ids,) if ids is not None else ()).fetchall()
    return {r["company_id"]: rules.evaluate(r["fin"], r["entered"], t=t) for r in rows}


def shape(r, verdict, t, today, note_keys):
    return {"id": r["id"], "cin": r["cin"], "name": r["name"],
            "inc": int(r["inc"].strftime("%Y%m%d")) if r["inc"] else 0,
            **{k: r[k] or "" for k in ENC}, **{k: r[k] for k in TAGS}, **{k: r[k] for k in NUMS},
            "screen": rough_screen(r, t, today), "ipo": verdict["verdict"] if verdict else "",
            "v": r["version"], "custom": {k: v for k, v in r["custom"].items() if k not in note_keys}}


def rows_for(c, where, args):
    rows = c.execute(f"{SELECT} {where}", args).fetchall()
    t, today = thresholds(c), dt.date.today()
    notes = {x["key"] for x in columns(c) if x["type"] == "notes"}
    ver = verdicts(c, [r["id"] for r in rows] if len(rows) < 5000 else None)
    return [shape(r, ver.get(r["id"]), t, today, notes) for r in rows]


def _build(c):
    version = c.execute("select coalesce(max(version),0) v from cbci.company").fetchone()["v"]
    rows = rows_for(c, "order by id", ())
    out = {"version": version, "dataset": dataset_id(c), "columns": columns(c), "n": len(rows)}
    for k in ["id", "cin", "name", "inc", "v"] + NUMS:
        out[k] = [r[k] for r in rows]
    for k in ENC + ["screen", "ipo"]:
        d = sorted({r[k] for r in rows})
        m = {x: i for i, x in enumerate(d)}
        out[k] = {"d": d, "i": [m[r[k]] for r in rows]}
    for k in TAGS:
        d = sorted({t for r in rows for t in r[k]})
        m = {x: i for i, x in enumerate(d)}
        out[k] = {"d": d, "i": [[m[t] for t in r[k]] for r in rows]}
    out["custom"] = {}
    for i, r in enumerate(rows):
        for key, val in r["custom"].items():
            out["custom"].setdefault(key, {})[i] = val
    raw = json.dumps(out, separators=(",", ":"), default=str).encode()
    return {"version": version, "dataset": out["dataset"], "columns": json.dumps(out["columns"]), "gz": gzip.compress(raw, 6)}


def snapshot():
    global _snap
    with _lock, tx() as c:
        stale = (_snap is None or _snap["dataset"] != dataset_id(c) or _snap["columns"] != json.dumps(columns(c))
                 or c.execute("select count(*) n from cbci.company where version > %s", (_snap["version"],)).fetchone()["n"] > 500)
        if stale:
            _snap = _build(c)
        return _snap


def invalidate():
    global _snap
    _snap = None
