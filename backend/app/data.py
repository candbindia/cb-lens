"""The compact list the browser filters. Cached and rebuilt only when enough has changed."""
import datetime as dt, gzip, json, threading
from .db import read
from . import rules

ENC = ["district", "city", "pin", "entity_type", "status"]
TAGS = ["sectors", "subsectors"]
NUMS = ["cap", "auth_cap", "revenue", "profit", "ebitda", "equity"]
SELECT = """select id,cin,name,inc,district,city,pin,entity_type,status,listed,sectors,subsectors,cap,auth_cap,revenue,profit,ebitda,equity,
                   fin_date,custom,version from cbci.company"""
# small pieces most pages need, written so they can ride along inside a bigger question
THRESHOLDS = "(select value from cbci.setting where key='thresholds')"
DATASET = "(select value from cbci.setting where key='dataset_id')"
COLUMNS = """(select coalesce(json_agg(json_build_object('key',key,'label',label,'type',type,'options',options) order by id),'[]')
              from cbci.custom_column where not deleted)"""
_lock = threading.Lock()
_snap = None


def with_defaults(t):
    return {**rules.DEFAULTS, **(t or {})}


def thresholds(c):
    return with_defaults(c.execute(f"select {THRESHOLDS} t").fetchone()["t"])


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


def verdicts(c, t):
    rows = c.execute("select company_id,fin,entered from cbci.codissia where company_id is not null order by id desc").fetchall()
    return {r["company_id"]: rules.evaluate(r["fin"], r["entered"], t=t) for r in rows}


def shape(r, verdict, t, today, note_keys):
    return {"id": r["id"], "cin": r["cin"], "name": r["name"],
            "inc": int(r["inc"].strftime("%Y%m%d")) if r["inc"] else 0,
            **{k: r[k] or "" for k in ENC}, **{k: r[k] for k in TAGS}, **{k: r[k] for k in NUMS},
            "screen": rough_screen(r, t, today), "ipo": verdict["verdict"] if verdict else "",
            "v": r["version"], "custom": {k: v for k, v in r["custom"].items() if k not in note_keys}}


def notes_of(cols):
    return {x["key"] for x in cols if x["type"] == "notes"}


def rows_for(c, where, args):
    """The companies that changed, shaped for the list. Everything comes in one trip."""
    rows = c.execute(f"""select m.*, k.fin, k.entered, {THRESHOLDS} t, {COLUMNS} cols from ({SELECT} {where}) m
                         left join lateral (select fin, entered from cbci.codissia where company_id=m.id order by id limit 1) k on true""", args).fetchall()
    if not rows:
        return []
    t, today, notes = with_defaults(rows[0]["t"]), dt.date.today(), notes_of(rows[0]["cols"])
    return [shape(r, rules.evaluate(r["fin"], r["entered"], t=t) if r["fin"] is not None else None, t, today, notes) for r in rows]


def _build(c):
    version = c.execute("select greatest((select max(version) from cbci.company), (select max(version) from cbci.removed), 0) v").fetchone()["v"]
    t, cols, today = thresholds(c), columns(c), dt.date.today()
    ver, notes = verdicts(c, t), notes_of(cols)
    rows = [shape(r, ver.get(r["id"]), t, today, notes) for r in c.execute(f"{SELECT} order by id")]
    out = {"version": version, "dataset": dataset_id(c), "columns": cols, "n": len(rows)}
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
    with _lock, read() as c:
        now = _snap and c.execute(f"""select {DATASET} dataset, {COLUMNS} columns,
                                      (select count(*) from cbci.company where version > %(v)s) n,
                                      exists(select 1 from cbci.removed where version > %(v)s) gone""", {"v": _snap["version"]}).fetchone()
        if not now or _snap["dataset"] != (now["dataset"] or "") or _snap["columns"] != json.dumps(now["columns"]) or now["n"] > 500 or now["gone"]:
            _snap = _build(c)
        return _snap


def invalidate():
    global _snap
    _snap = None
