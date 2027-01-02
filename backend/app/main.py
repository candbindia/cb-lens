from contextlib import asynccontextmanager
import datetime as dt, io, os, re, threading
from pathlib import Path
from fastapi import Body, Depends, FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from psycopg.types.json import Jsonb
from . import asking, auth, compare, data, imports, matching, people, playground, rules, saving, upload
import load
from .db import cut_off, read, tx, next_version

@asynccontextmanager
async def upgrade(_):
    # a database made by an earlier version gets the new columns before the first request
    with tx() as c:
        c.execute((Path(__file__).parents[1] / "schema.sql").read_text(encoding="utf-8"))
    # the first person of the day shouldn't wait for the list to be put together
    threading.Thread(target=data.snapshot, daemon=True).start()
    yield


app = FastAPI(lifespan=upgrade, title="C&B Lens", docs_url=None, redoc_url=None, openapi_url=None)


class AskAgain(APIRoute):
    """An online database closes a line nobody has used for a while. A lookup that meets a closed one is simply asked again."""
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def handler(request):
            try:
                return await handle(request)
            except Exception as e:
                if request.method != "GET" or not cut_off(e):
                    raise
                return await handle(request)
        return handler


app.router.route_class = AskAgain
app.add_middleware(GZipMiddleware, minimum_size=1000)

TEXT = ["name", "district", "city", "pin", "address", "emails", "status", "entity_type", "website"]
NUMBER = ["cap", "revenue", "profit", "ebitda", "employees"]
LISTS = ["sectors", "subsectors"]
DATED = ["fin_date"]   # the year-end the latest figures belong to
TYPES = ["text", "number", "date", "dropdown", "yesno", "notes"]


@app.middleware("http")
async def headers(request, call_next):
    r = await call_next(request)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "no-referrer"
    # the page may only run its own code, and only talk to this server and the sign-in service
    r.headers["Content-Security-Policy"] = ("default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; "
                                            f"base-uri 'none'; frame-ancestors 'none'; form-action 'self'; connect-src 'self' {auth.SUPABASE_URL}").strip()
    if request.headers.get("x-forwarded-proto") == "https":
        r.headers["Strict-Transport-Security"] = "max-age=31536000"
    if request.url.path.startswith("/api/"):
        r.headers["Cache-Control"] = "no-store"
    elif r.status_code < 400:
        # a built file's name changes whenever its content does, so browsers may keep it; the page itself is always checked
        r.headers["Cache-Control"] = "public, max-age=31536000, immutable" if request.url.path.startswith("/assets/") else "no-cache"
    return r


def bad(msg, code=400):
    raise HTTPException(code, msg)


# ---------- session and list ----------
@app.get("/api/config")
def config():
    return {"mode": auth.MODE, "supabaseUrl": auth.SUPABASE_URL, "key": auth.KEY, "manage": auth.MANAGE}


@app.post("/api/login")
def login(body: dict = Body(...)):
    if auth.MODE != "local":
        bad("Sign in through Supabase", 404)
    return {"token": auth.local_login(str(body.get("email", "")), str(body.get("password", "")))}


@app.post("/api/forgot")
def forgot(body: dict = Body(...)):
    return people.forgot(body.get("email"))


@app.post("/api/password")
def choose_password(request: Request, body: dict = Body(...), u=Depends(auth.anyone)):
    return people.choose(u, request.headers["authorization"][7:], str(body.get("next") or ""))


@app.get("/api/me")
def me(u=Depends(auth.user)):
    with read() as c:
        x = c.execute(f"""select {data.THRESHOLDS} thresholds, (select count(*) from cbci.conflict) conflicts,
                                 (select count(*) from cbci.codissia) pipeline, (select count(*) from cbci.ipo_listing) listed,
                                 (select max(at) from cbci.upload where undone_at is null) uploaded,
                                 (select count(*) from cbci.play_list where owner=%s) lists, {people.ASKS} asks""", (u["email"],)).fetchone()
    if u["role"] != "admin":
        x.pop("asks")
    return {**u, **x, "ai": asking.ON, "thresholds": data.with_defaults(x["thresholds"])}


@app.post("/api/ask")
def ask_ai(body: dict = Body(...), u=Depends(auth.user)):
    """A question the browser could not fully read by itself. Changes nothing; the answer is a filled-in filter form."""
    q = str(body.get("q") or "").strip()
    if not 3 <= len(q) <= asking.LONGEST:
        bad(f"Ask in 3 to {asking.LONGEST} letters")
    return asking.ask(q, u["email"])


@app.get("/api/snapshot")
def snapshot(u=Depends(auth.user)):
    s = data.snapshot()
    return Response(s["gz"], media_type="application/json", headers={"Content-Encoding": "gzip"})


@app.get("/api/changes")
def changes(since: int, dataset: str, u=Depends(auth.user)):
    # every open screen asks this every few seconds, and the answer is nearly always "nothing", so that costs one trip
    with read() as c:
        x = c.execute(f"""select {data.DATASET} dataset, {data.COLUMNS} columns, (select count(*) from cbci.company where version > %(v)s) n,
                                 (select coalesce(json_agg(json_build_object('id',company_id,'v',version)),'[]') from cbci.removed where version > %(v)s) gone""",
                      {"v": since}).fetchone()
        if dataset != (x["dataset"] or "") or x["n"] > 3000:
            return {"reset": True}
        rows = data.rows_for(c, "where version > %s", (since,)) if x["n"] else []
        return {"version": max([since] + [r["v"] for r in rows + x["gone"]]), "rows": rows, "columns": x["columns"], "removed": [r["id"] for r in x["gone"]]}


# ---------- company profile ----------
def company_or_404(c, cid, lock=False):
    r = c.execute("select * from cbci.company where id=%s" + (" for update" if lock else ""), (cid,)).fetchone()
    return r or bad("Company not found", 404)


def codissia_view(row, t, company=None):
    cap = company["cap"] / 1e7 if company and company["cap"] is not None else None
    return {**row, **rules.evaluate(row["fin"], row["entered"], cap, t), "ratios": rules.ratios(row["fin"])}


# tags the source data often attaches to ordinary businesses; only used for peers if nothing else exists
WEAK_TAGS = {"Foundations", "Nonprofits"}


def peers(c, r, basis=None):
    options = r["subsectors"] or r["sectors"]
    if not options:
        return None
    col = "subsectors" if r["subsectors"] else "sectors"
    tag = basis if basis in options else next((t for t in options if t not in WEAK_TAGS), options[0])
    rev = r["revenue"] if r["revenue"] and r["revenue"] > 0 else None
    mine = {"Revenue": rev, "Net profit": r["profit"], "Profit margin": r["profit"] / rev if rev and r["profit"] is not None else None}
    exprs = {"Revenue": "revenue", "Net profit": "profit", "Profit margin": "case when revenue>0 then profit/revenue end"}
    known = [k for k in mine if mine[k] is not None]
    # how many others have the figure, and how many this company beats
    ranks = "".join(f""", count(*) filter (where other and {exprs[k]} is not null) of{i},
        count(*) filter (where other and {exprs[k]} < %(m{i})s) below{i}""" for i, k in enumerate(known))
    near = "abs(ln(revenue)-ln(%(rev)s)) + case when district=%(district)s then 0 else 0.7 end" if rev else "revenue desc"
    x = c.execute(f"""with base as materialized (select id,name,district,revenue,profit,ebitda,inc, revenue>0 and id<>%(id)s other
                                                 from cbci.company where {col} @> array[%(tag)s] and status='Active'),
                           close as (select *, row_number() over (order by {near}) spot from (select * from base where other) o order by spot limit 8)
        select count(*) companies,
        count(*) filter (where inc >= current_date - interval '3 years') new3,
        count(*) filter (where inc < current_date - interval '3 years' and inc >= current_date - interval '6 years') prev3,
        count(*) filter (where revenue>0 and profit is not null) with_fin,
        count(*) filter (where revenue>0 and profit>0) profitable,
        percentile_cont(0.5) within group (order by {exprs["Profit margin"]}) filter (where revenue>0 and profit is not null) median_margin,
        (select coalesce(json_agg(json_build_object('id',id,'name',name,'district',district,'revenue',revenue,'profit',profit,'ebitda',ebitda)
                                  order by spot),'[]') from close) close{ranks} from base""",
                  {"id": r["id"], "tag": tag, "rev": rev, "district": r["district"], **{f"m{i}": mine[k] for i, k in enumerate(known)}}).fetchone()
    close = x.pop("close")
    got = [(k, x.pop(f"of{i}"), x.pop(f"below{i}")) for i, k in enumerate(known)]
    rank = [{"metric": k, "beats": below / of, "of": of} for k, of, below in got if of]
    stats = x
    return {"basis": tag, "options": options, "close": close, "stats": stats, "rank": rank}


@app.get("/api/companies/{cid}/compare")
def compare_company(cid: int, by: str | None = None, tag: str | None = None, district: bool = False, similar: bool = False,
                    u=Depends(auth.user)):
    with read() as c:
        return compare.build(c, company_or_404(c, cid), by, tag, district, similar)


@app.get("/api/companies/{cid}/versus/{other}")
def versus_company(cid: int, other: int, u=Depends(auth.user)):
    with read() as c:
        rows = {r["id"]: r for r in c.execute(f"""select m.*, k.fin, k.entered, {data.THRESHOLDS} t from cbci.company m
            left join lateral (select fin, entered from cbci.codissia where company_id=m.id order by entered desc, id limit 1) k on true
            where m.id = any(%s)""", ([cid, other],))}
    a, b = (rows.get(i) or bad("Company not found", 404) for i in (cid, other))
    out = compare.versus(a, b)
    for side, r in ((out["mine"], a), (out["other"], b)):
        side["ipo"] = screened(r, r["cap"], data.with_defaults(r["t"])) if r["fin"] is not None else None
    return out


@app.get("/api/companies/{cid}")
def company(cid: int, basis: str | None = None, u=Depends(auth.user)):
    # everything about the company in one question; only its peers need a second
    with read() as c:
        r = c.execute(f"""select m.*, {data.THRESHOLDS} _t,
            (select coalesce(json_agg(k order by k.id),'[]') from cbci.codissia k where company_id=m.id) _cod,
            (select coalesce(json_agg(h order by h.id desc),'[]') from (select * from cbci.history where company_id=m.id
                or codissia_id = any(array(select id from cbci.codissia where company_id=m.id)) order by id desc limit 100) h) _hist,
            (select row_to_json(f) from (select stage, description, founders, equity_cr, valuation_cr, tracxn_url from cbci.funded_company
                where company_id=m.id order by id limit 1) f) _about,
            (select coalesce(json_agg(json_build_object('on_date',on_date,'round',round,'equity',equity,'amount_cr',amount_cr,'investors',investors,
                'post_money_cr',post_money_cr,'source_link',source_link) order by on_date desc nulls last, id),'[]')
                from cbci.funding_round where company_id=m.id) _rounds
            from cbci.company m where id=%s""", (cid,)).fetchone() or bad("Company not found", 404)
        t, cod, hist, funded, rounds = data.with_defaults(r.pop("_t")), r.pop("_cod"), r.pop("_hist"), r.pop("_about"), r.pop("_rounds")
        flags = []
        if r["profit"] is not None and r["profit"] < 0:
            flags.append("Loss in the latest year on record")
        if r["status"] != "Active":
            flags.append(f"Status at registrar: {r['status']}")
        if r["active_loans"]:
            flags.append(f"{int(r['active_loans'])} active {'loan' if int(r['active_loans']) == 1 else 'loans'}")
        if r["rating"] and re.search(r"\bD\b|\bC\b", r["rating"]):
            flags.append(f"Weak credit rating: {r['rating']}")
        if all(r[k] is None for k in ("revenue", "profit", "ebitda")):
            flags.append("No financials on record")
        elif r["fin_date"] is None:
            flags.append("The year of these figures is not on record")
        elif r["fin_date"] < dt.date(dt.date.today().year - 2, 3, 31):
            flags.append(f"Financials are old (as on {r['fin_date']:%b %Y})")
        return {"funding": {"about": funded, "rounds": rounds} if funded or rounds else None,
                "company": r, "codissia": [codissia_view(x, t, r) for x in cod], "history": hist, "flags": flags,
                "peers": peers(c, r, basis), "screen": data.rough_screen(r, t, dt.date.today())}


# ---------- editing ----------
def clean(field, value, col=None):
    if value in (None, ""):
        if field == "name":
            bad("Name cannot be empty")
        return [] if field in LISTS else None
    kind = col["type"] if col else ("number" if field in NUMBER else "list" if field in LISTS else "text")
    if kind == "number":
        try:
            x = float(value)
        except (TypeError, ValueError):
            bad(f"{field}: enter a number")
        if x != x or abs(x) > 1e16:
            bad(f"{field}: number out of range")
        return x
    if kind == "list":
        items = value if isinstance(value, list) else str(value).split(",")
        return list(dict.fromkeys(str(t).strip()[:80] for t in items if str(t).strip()))[:20]
    s = str(value).strip()[:5000 if kind == "notes" else 500]
    if field in DATED:
        try:
            d = dt.date.fromisoformat(s)
        except ValueError:
            bad("Year of figures: choose a year")
        if not dt.date(1980, 1, 1) <= d <= dt.date.today():
            bad("Year of figures: that year hasn't ended yet, or is too far back")
        return d.isoformat()
    if kind == "date":
        try:
            dt.date.fromisoformat(s)
        except ValueError:
            bad("Enter a date as YYYY-MM-DD")
    if kind == "dropdown" and s not in col["options"]:
        bad("Choose one of the listed options")
    if kind == "yesno" and s not in ("Yes", "No"):
        bad("Choose Yes or No")
    return s


def plain(v):
    """A date the way it is written in the history: as text."""
    return v.isoformat() if isinstance(v, dt.date) else v


# goes at the end of a statement that starts "with done as (update ...)", so a change and its record are saved in one trip
RECORD = """insert into cbci.history(company_id,codissia_id,field,old,new,user_email)
            select %(cid)s, %(cod)s, x->>'field', x->'old', x->'new', %(email)s from jsonb_array_elements(%(log)s) with ordinality a(x,n) order by n"""


def save_fields(c, r, edits, email, version):
    """Write the changed fields of a locked row and record each one, all in one trip."""
    keys = [f[7:] for f in edits if f.startswith("custom.")]
    cols = {x["key"]: x for x in c.execute("select * from cbci.custom_column where key = any(%s) and not deleted", (keys,))} if keys else {}
    custom, put, log = dict(r["custom"]), {}, []
    for field, value in edits.items():
        if field.startswith("custom."):
            key = field[7:]
            col = cols.get(key) or bad("No such column")
            value, old = clean(field, value, col), custom.get(key)
            custom[key] = value
            if value is None:
                del custom[key]
        elif field in TEXT + NUMBER + LISTS + DATED:
            value, old = clean(field, value), plain(r[field])
            if old != value:
                put[field] = value
        else:
            bad("This field cannot be edited")
        if old != value:
            log.append({"field": field, "old": old, "new": value})
    if not log:
        return
    # Revenue, profit, EBITDA and their year describe one year. Once the team sets one, a later file can't change only the others.
    held = sorted({*r["overrides"], *put, *(load.FIGURES if set(put) & set(load.FIGURES) else ())})
    c.execute("with done as (update cbci.company set custom=%(custom)s, overrides=%(held)s::text[], version=%(v)s, updated_at=now()"
              + "".join(f', "{f}"=%(new_{f})s' for f in put) + " where id=%(cid)s) " + RECORD,
              {"custom": Jsonb(custom), "held": held, "v": version, "cid": r["id"], "cod": None, "email": email, "log": Jsonb(log),
               **{f"new_{f}": v for f, v in put.items()}})


@app.patch("/api/companies/{cid}")
def edit(cid: int, body: dict = Body(...), u=Depends(auth.user)):
    edits = body.get("changes")
    if not isinstance(edits, dict) or not edits:
        bad("Nothing to change")
    with tx() as c:
        v = next_version(c)
        r = company_or_404(c, cid, lock=True)
        if body.get("version") != r["version"]:
            bad("Someone else changed this company while you were editing. It has been reloaded; check and save again.", 409)
        save_fields(c, r, edits, u["email"], v)
    return {"ok": True}


THIS_YEAR = lambda: dt.date.today().year


@app.post("/api/companies")
def add_company(body: dict = Body(...), u=Depends(auth.user)):
    """One company, typed in by hand. What is filled in counts as the team's own value, so a later file can't overwrite it."""
    cin = re.sub(r"\s", "", str(body.get("cin") or "")).upper()
    if not (load.CIN.match(cin) or load.FOREIGN.match(cin)):
        bad("That isn't a valid CIN. It has 21 letters and numbers, like U29120TZ1987PTC002149. An LLP number looks like AAB-1234.")
    fields = body.get("fields")
    if not isinstance(fields, dict) or not set(fields) <= set(TEXT + NUMBER + LISTS + DATED):
        bad("This field cannot be filled in here")
    values = {f: clean(f, v) for f, v in fields.items()}
    values = {f: v for f, v in values.items() if v not in (None, [])}
    if not values.get("name"):
        bad("Name cannot be empty")
    if "district" in values:
        values["district"] = load.DISTRICT_FIX.get(values["district"], values["district"])
    year = body.get("year")
    if year not in (None, ""):
        if not str(year).isdigit() or not 1800 <= int(year) <= THIS_YEAR():
            bad(f"Year: enter a year up to {THIS_YEAR()}")
        year = dt.date(int(year), 1, 1)   # only the year is known; a file's exact date replaces it later
    with tx() as c:
        v = next_version(c)
        same = c.execute("select id, name from cbci.company where cin=%s", (cin,)).fetchone()
        if same:
            bad(f"{same['name']} already has this CIN.", 409)
        cols = list(values)
        held = sorted({*cols, *(load.FIGURES if set(cols) & set(load.FIGURES) else ())})
        cid = c.execute(f"""insert into cbci.company(cin,inc,listed,source,overrides,version,{",".join(cols)})
                            values(%s,%s,%s,'team',%s,%s,{",".join(["%s"] * len(cols))}) returning id""",
                        [cin, year or None, "Yes" if cin[0] == "L" and "-" not in cin else "No", held, v] + list(values.values())).fetchone()["id"]
        c.execute("insert into cbci.history(company_id,field,old,new,user_email) values(%s,'created',null,%s,%s)", (cid, Jsonb(values["name"]), u["email"]))
        # a CODISSIA company still waiting for a match is linked by its name, the way the loader does it
        mine = load.norm(values["name"])
        if sum(load.norm(r["name"]) == mine for r in c.execute("select name from cbci.company")) == 1:
            waiting = [r["id"] for r in c.execute("select id, name from cbci.codissia where company_id is null") if load.norm(r["name"]) == mine]
            if len(waiting) == 1:
                c.execute("update cbci.codissia set company_id=%s, version=%s where id=%s", (cid, v, waiting[0]))
    return {"id": cid}


@app.delete("/api/companies/{cid}")
def remove_company(cid: int, u=Depends(auth.admin)):
    """Only for companies added by hand. One that has come in with a file since then belongs to the list."""
    with tx() as c:
        v = next_version(c)
        r = company_or_404(c, cid, lock=True)
        if r["source"] not in ("team", "list"):
            bad("Only companies your team added, by hand or from a list, can be removed. This one is in your files.")
        whole = c.execute("select to_jsonb(x) j from cbci.company x where id=%s", (cid,)).fetchone()["j"]
        c.execute("delete from cbci.conflict where company_id=%s", (cid,))
        c.execute("delete from cbci.codissia where company_id=%s and source='team'", (cid,))
        for t in ("codissia", "ipo_listing", "funded_company", "funding_round"):
            c.execute(f"update cbci.{t} set company_id=null where company_id=%s", (cid,))
        c.execute("delete from cbci.company where id=%s", (cid,))
        c.execute("insert into cbci.removed values(%s,%s) on conflict(company_id) do update set version=excluded.version", (cid, v))
        # the whole row is kept in the history, so a mistake can still be put right in the database
        c.execute("insert into cbci.history(company_id,field,old,new,user_email) values(%s,'removed',%s,null,%s)", (cid, Jsonb(whole), u["email"]))
    data.invalidate()
    return {"ok": True}


def set_fin(c, row, many, email, v):
    """Write one or more three-year figures on a locked row and record each one, all in one trip."""
    fin, log = dict(row["fin"]), []
    for x in many:
        metric, year = x.get("metric"), x.get("year")
        if metric not in rules.METRICS or year not in (0, 1, 2):
            bad("Unknown figure")
        value = clean("employees", x.get("value"))
        series = (list(fin.get(metric) or []) + [None] * 3)[:3]
        old, series[year] = series[year], value
        if old != value:
            fin[metric] = series
            log.append({"field": f"fin.{metric}.{year}", "old": old, "new": value})
    if log:
        c.execute("""with done as (update cbci.codissia set fin=%(fin)s, edited=true, entered=true, version=%(v)s where id=%(cod)s),
                          seen as (update cbci.company set version=%(v)s where id=%(cid)s) """ + RECORD,
                  {"fin": Jsonb(fin), "v": v, "cod": row["id"], "cid": row["company_id"], "email": email, "log": Jsonb(log)})


@app.patch("/api/codissia/{cod_id}/fin")
def edit_fin(cod_id: int, body: dict = Body(...), u=Depends(auth.user)):
    with tx() as c:
        v = next_version(c)
        row = c.execute("select id, company_id, fin, version from cbci.codissia where id=%s for update", (cod_id,)).fetchone() or bad("Not found", 404)
        if body.get("version") != row["version"]:
            bad("Someone else changed these figures. They have been reloaded; check and save again.", 409)
        set_fin(c, row, figures(body), u["email"], v)
    return {"ok": True}


def figures(body):
    """One figure, or several saved together."""
    many = body.get("figures")
    if many is None:
        return [body]
    if not isinstance(many, list) or not many or len(many) > 18 or not all(isinstance(x, dict) for x in many):
        bad("Nothing to change")
    return many


@app.post("/api/companies/{cid}/figures")
def start_figures(cid: int, body: dict = Body(...), u=Depends(auth.user)):
    """Three-year figures for a company that is not in the CODISSIA file yet. It then joins the IPO pipeline."""
    many = figures(body)
    with tx() as c:
        v = next_version(c)
        r = company_or_404(c, cid, lock=True)
        if c.execute("select 1 from cbci.codissia where company_id=%s", (cid,)).fetchone():
            bad("Someone else has just added figures for this company. It has been reloaded; check and save again.", 409)
        # the key the CODISSIA loader would use, so a later file updates this row instead of adding a second one
        key = f"{load.norm(r['name'])}#1"
        if c.execute("select 1 from cbci.codissia where key=%s", (key,)).fetchone():
            key = f"company:{cid}"
        cod = c.execute("insert into cbci.codissia(key,company_id,name,sector,edited,entered,version,source) values(%s,%s,%s,%s,true,true,%s,'team') returning id, company_id, fin",
                        (key, cid, r["name"], (r["sectors"] or [None])[0], v)).fetchone()
        set_fin(c, cod, many, u["email"], v)
        c.execute("update cbci.company set version=%s where id=%s", (v, cid))
    return {"ok": True}


@app.post("/api/history/{hid}/undo")
def undo(hid: int, u=Depends(auth.user)):
    with tx() as c:
        v = next_version(c)
        h = c.execute("select * from cbci.history where id=%s", (hid,)).fetchone() or bad("Not found", 404)
        if h["field"] in ("created", "removed"):
            bad("Adding a company can't be undone here. An Admin can remove it.")
        later = "The value has changed again since then. Undo the newer change first."
        if h["field"].startswith("fin."):
            _, metric, year = h["field"].split(".")
            row = c.execute("select id, company_id, fin from cbci.codissia where id=%s for update", (h["codissia_id"],)).fetchone()
            if (row["fin"].get(metric) or [None] * 3)[int(year)] != h["new"]:
                bad(later, 409)
            set_fin(c, row, [{"metric": metric, "year": int(year), "value": h["old"]}], u["email"], v)
        else:
            r = company_or_404(c, h["company_id"], lock=True)
            cur = r["custom"].get(h["field"][7:]) if h["field"].startswith("custom.") else plain(r[h["field"]])
            if cur != h["new"]:
                bad(later, 409)
            save_fields(c, r, {h["field"]: h["old"]}, u["email"], v)
    return {"ok": True}


# ---------- custom columns ----------
def options_of(body):
    return list(dict.fromkeys(str(o).strip()[:80] for o in body.get("options") or [] if str(o).strip()))[:100]


@app.post("/api/columns")
def add_column(body: dict = Body(...), u=Depends(auth.user)):
    label, kind, opts = str(body.get("label", "")).strip()[:40], body.get("type"), options_of(body)
    if not label or kind not in TYPES:
        bad("Give the column a name and a type")
    if kind == "dropdown" and not opts:
        bad("Add at least one option")
    with tx() as c:
        next_version(c)
        if c.execute("select 1 from cbci.custom_column where lower(label)=lower(%s) and not deleted", (label,)).fetchone():
            bad("A column with that name already exists")
        n = c.execute("select count(*) n from cbci.custom_column").fetchone()["n"] + 1
        key = f"c{n}_" + re.sub("[^a-z0-9]+", "_", label.lower())[:24]
        c.execute("insert into cbci.custom_column(key,label,type,options,created_by) values(%s,%s,%s,%s,%s)",
                  (key, label, kind, Jsonb(opts), u["email"]))
    return {"key": key}


@app.patch("/api/columns/{key}")
def change_column(key: str, body: dict = Body(...), u=Depends(auth.admin)):
    with tx() as c:
        if str(body.get("label", "")).strip():
            c.execute("update cbci.custom_column set label=%s where key=%s", (body["label"].strip()[:40], key))
        if "options" in body:
            c.execute("update cbci.custom_column set options=%s where key=%s and type='dropdown'", (Jsonb(options_of(body)), key))
    data.invalidate()
    return {"ok": True}


@app.delete("/api/columns/{key}")
def delete_column(key: str, u=Depends(auth.admin)):
    with tx() as c:  # hidden, not erased, so the values can be recovered
        c.execute("update cbci.custom_column set deleted=true where key=%s", (key,))
    data.invalidate()
    return {"ok": True}


# ---------- IPO pipeline ----------
@app.get("/api/listings")
def listings(u=Depends(auth.user)):
    with read() as c:
        # the file numbers its rows 1..n on each sheet, and rows are stored in file order
        rows = c.execute("""select row_number() over (partition by board order by id) sno, board, name, company_id, listed_on,
                              location, state, sector, subsector, industry, issue_size_cr size, pe, exchange, merchant_banker banker
                            from cbci.ipo_listing order by id""").fetchall()
    return [{**r, "listed_on": r["listed_on"] and r["listed_on"].isoformat()} for r in rows]


def screened(row, cap, t):
    """The three-year verdict and the four checks for one company."""
    cap = cap / 1e7 if cap is not None else None
    e = rules.evaluate(row["fin"], row["entered"], cap, t)
    # evaluate() words the capital check only for a company that fits an SME route
    within = e["capital"] or ("" if cap is None else "Above" if cap > t["sme_capital_cap"] else "Within")
    return {"verdict": e["verdict"], "status": e["status"], "capital": e["capital"], "marks": rules.marks(row["fin"], e, within)}


def pipeline(c):
    out = []
    rows = c.execute(f"""select k.*, m.cin, m.cap, m.district, m.custom, {data.THRESHOLDS} t from cbci.codissia k
                          left join cbci.company m on m.id=k.company_id order by k.id""").fetchall()
    t = data.with_defaults(rows[0]["t"]) if rows else None
    for r in rows:
        x = rules.ratios(r["fin"])
        years = ((r["fin"].get("revenue") or []) + [None] * 3)[:3]
        out.append({"id": r["id"], "company_id": r["company_id"], "name": r["name"], "cin": r["cin"], "sector": r["sector"],
                    "district": r["district"], "custom": r["custom"] or {}, "contacts": len(r["contacts"]),
                    **screened(r, r["cap"], t),
                    "revenue": years[0], "years": years, "growth": x["growth"][0],
                    "ebitda_margin": x["ebitda_margin"][0], "pat_margin": x["pat_margin"][0]})
    return out


@app.get("/api/ipo")
def ipo(u=Depends(auth.user)):
    with read() as c:
        return pipeline(c)


@app.post("/api/ipo/export")
def ipo_export(body: dict = Body(...), u=Depends(auth.user)):
    ids = export_ids(body, u)
    with read() as c:
        rows, cols = {r["id"]: r for r in pipeline(c)}, data.columns(c)
    head = ["Company", "CIN", "Sector", "District", "Route", "Status", "Capital"] + [f"Revenue {y} (Cr)" for y in rules.YEARS] + [
        "Revenue growth %", "EBITDA margin %", "Profit margin %", "EBITDA check", "Net worth check", "Assets check", "Capital check"]
    say = {"yes": "Met", "no": "Not met", "?": "Not on record", "": "Not needed"}

    def line(r):
        m = r["marks"]
        return [r["name"], r["cin"], r["sector"], r["district"], r["verdict"] or "No figures yet", r["status"], r["capital"], *r["years"],
                *(None if r[k] is None else round(r[k] * 100, 2) for k in ("growth", "ebitda_margin", "pat_margin")),
                *(say[m[k]] if m else None for k in ("ebitda", "networth", "assets", "capital")), *(r["custom"].get(x["key"]) for x in cols)]
    return workbook("IPO pipeline", head + [x["label"] for x in cols], [line(rows[i]) for i in ids if i in rows], "ipo-pipeline.xlsx")


@app.get("/api/codissia/{cod_id}")
def codissia_one(cod_id: int, u=Depends(auth.user)):
    with read() as c:
        row = c.execute(f"""select k.*, {data.THRESHOLDS} _t, (select coalesce(json_agg(h order by h.id desc),'[]') from
            (select * from cbci.history where codissia_id=k.id order by id desc limit 50) h) _hist
            from cbci.codissia k where id=%s""", (cod_id,)).fetchone() or bad("Not found", 404)
    t, hist = data.with_defaults(row.pop("_t")), row.pop("_hist")
    return {"codissia": [codissia_view(row, t)], "history": hist}


@app.post("/api/codissia/{cod_id}/link")
def link(cod_id: int, body: dict = Body(...), u=Depends(auth.admin)):
    with tx() as c:
        v = next_version(c)
        m = c.execute("select id from cbci.company where cin=%s", (str(body.get("cin", "")).strip().upper(),)).fetchone()
        if not m:
            bad("No company with that CIN", 404)
        c.execute("update cbci.codissia set company_id=%s, version=%s where id=%s", (m["id"], v, cod_id))
        c.execute("update cbci.company set version=%s where id=%s", (v, m["id"]))
    return {"ok": True}


# ---------- export ----------
EXPORT = {"name": "Company", "cin": "CIN", "inc": "Incorporated", "entity_type": "Entity type", "status": "Status",
          "district": "District", "city": "City", "pin": "PIN", "sectors": "Sector", "subsectors": "Sub-sector",
          "cap": "Paid-up capital (INR)", "revenue": "Revenue (INR)", "profit": "Net profit (INR)",
          "ebitda": "EBITDA (INR)", "equity": "Equity raised (INR)", "emails": "Email", "address": "Address", "website": "Website"}


def export_ids(body, u):
    if not u["can_export"]:
        bad("Export is switched off for your account. Ask your Admin.", 403)
    return [int(i) for i in body.get("ids", [])] or bad("Nothing to export")


def workbook(title, head, rows, filename):
    wb = Workbook(write_only=True)
    ws = wb.create_sheet(title)
    ws.append(head)

    def cell(v):
        if isinstance(v, list):
            v = ", ".join(v)
        x = WriteOnlyCell(ws, value=v)
        if isinstance(v, str):
            x.data_type = "s"  # text stays text, even if it starts with "="
        return x
    for r in rows:
        ws.append([cell(v) for v in r])
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.post("/api/export")
def export(body: dict = Body(...), u=Depends(auth.user)):
    ids = export_ids(body, u)
    with read() as c:
        rows = {r["id"]: r for r in c.execute("select * from cbci.company where id = any(%s)", (ids,))}
        cols = data.columns(c)
    return workbook("Companies", list(EXPORT.values()) + [x["label"] for x in cols],
                    [[rows[i][k] for k in EXPORT] + [rows[i]["custom"].get(x["key"]) for x in cols] for i in ids if i in rows], "companies.xlsx")


# ---------- saved views ----------
@app.get("/api/views")
def views(u=Depends(auth.user)):
    with read() as c:
        return c.execute("select * from cbci.saved_view where owner=%s or shared order by name", (u["email"],)).fetchall()


@app.post("/api/views")
def add_view(body: dict = Body(...), u=Depends(auth.user)):
    name = str(body.get("name", "")).strip()[:60]
    if not name or not isinstance(body.get("state"), dict):
        bad("Give the view a name")
    with tx() as c:
        c.execute("insert into cbci.saved_view(owner,name,shared,state) values(%s,%s,%s,%s)",
                  (u["email"], name, bool(body.get("shared")), Jsonb(body["state"])))
    return {"ok": True}


@app.delete("/api/views/{vid}")
def delete_view(vid: int, u=Depends(auth.user)):
    with tx() as c:
        c.execute("delete from cbci.saved_view where id=%s and (owner=%s or %s)", (vid, u["email"], u["role"] == "admin"))
    return {"ok": True}


# ---------- admin ----------
@app.post("/api/admin/upload")
async def upload_preview(request: Request, name: str, u=Depends(auth.admin)):
    blob = await whole(request, upload.MAX_BYTES, "That file is over 100 MB")
    return await run_in_threadpool(upload.preview, blob, name, u["email"])


@app.post("/api/admin/upload/{token}")
def upload_apply(token: str, u=Depends(auth.admin)):
    out = upload.apply(token, u["email"])
    data.invalidate()
    return out


@app.post("/api/admin/upload/{token}/check")
def upload_recheck(token: str, mode: str, u=Depends(auth.admin)):
    return upload.recheck(token, u["email"], mode)


@app.delete("/api/admin/upload/{token}")
def upload_cancel(token: str, u=Depends(auth.admin)):
    upload.drop(token, u["email"])
    return {"ok": True}


@app.post("/api/admin/uploads/{uid}/undo")
def upload_undo(uid: int, u=Depends(auth.admin)):
    out = upload.undo(uid, u["email"])
    data.invalidate()
    return out


# ---------- any other list: match its columns ----------
# everyone can match a list, to keep it in their own Playground. Only an Admin can preview or save it to the main data
async def whole(request, most, words):
    blob = bytearray()
    async for chunk in request.stream():
        blob += chunk
        if len(blob) > most:
            bad(words, 413)
    return bytes(blob)


@app.get("/api/admin/import/template")
def import_template(u=Depends(auth.user)):
    return workbook("Companies", ["Company name", "CIN", "District", "City", "Email", "Website", "Sector", "Revenue (₹ Cr)", "Net profit (₹ Cr)",
                                  "EBITDA (₹ Cr)", "Year of figures", "Employees"], [], "company-list-template.xlsx")


@app.post("/api/admin/import")
async def import_open(request: Request, name: str, u=Depends(auth.user)):
    blob = await whole(request, imports.MAX_BYTES, "That file is over 20 MB. Save only the sheet you need as a new file.")
    return await run_in_threadpool(imports.start, blob, name, u["email"], upload.known(blob), clean)


@app.post("/api/admin/import/{token}/look")
def import_look(token: str, body: dict = Body(...), u=Depends(auth.user)):
    """Another sheet, or another row as the headings."""
    heading = body.get("heading")
    if heading is not None and (not isinstance(heading, int) or not 0 <= heading <= 15):
        bad("Choose one of the first 15 rows")
    item = imports.mine(token, u["email"])
    sheet = body.get("sheet")
    return imports.look(item, sheet if sheet != item["sheet"] else None, heading if heading is not None else item["heading"] if sheet in (None, item["sheet"]) else None)


@app.post("/api/admin/import/{token}/read")
def import_read(token: str, body: dict = Body(...), u=Depends(auth.user)):
    return imports.read(imports.mine(token, u["email"]), body.get("match"), body.get("year") or "")


@app.post("/api/admin/import/{token}/find")
def import_find(token: str, body: dict = Body(...), u=Depends(auth.user)):
    """Which of these companies we have, and what the person decided about the unclear ones. Nothing is saved."""
    return matching.find(imports.mine(token, u["email"]), body)


@app.post("/api/admin/import/{token}/preview")
def import_preview(token: str, body: dict = Body(...), u=Depends(auth.admin)):
    """Every change this list would make. Nothing is saved."""
    return saving.preview(imports.mine(token, u["email"]), body.get("mode"))


@app.post("/api/admin/import/{token}/leftout")
def import_left_out(token: str, body: dict = Body(...), u=Depends(auth.admin)):
    head, rows = saving.left_out(imports.mine(token, u["email"]), body.get("mode") or "fill")
    return workbook("Not saved", head, rows, "rows-not-saved.xlsx")


@app.post("/api/admin/import/{token}/save")
def import_save(token: str, body: dict = Body(...), u=Depends(auth.admin)):
    if body.get("mode") not in ("fill", "replace"):
        bad("Choose how to use the list")
    out = saving.save(imports.mine(token, u["email"]), body["mode"], body.get("mark"), u["email"])
    imports.drop(token, u["email"])
    return out


@app.post("/api/admin/import/{token}/keep")
def import_keep(token: str, body: dict = Body(...), u=Depends(auth.user)):
    """Keep the list in this person's Playground."""
    out = playground.keep(imports.mine(token, u["email"]), body.get("name"), u["email"])
    imports.drop(token, u["email"])
    return out


@app.delete("/api/admin/import/{token}")
def import_close(token: str, u=Depends(auth.user)):
    imports.drop(token, u["email"])
    return {"ok": True}


# ---------- playground ----------
@app.get("/api/play")
def play_lists(u=Depends(auth.user)):
    return playground.lists(u["email"])


@app.get("/api/play/{lid}")
def play_show(lid: int, u=Depends(auth.user)):
    return playground.show(lid, u["email"])


@app.post("/api/play/{lid}/export")
def play_export(lid: int, body: dict = Body(...), u=Depends(auth.user)):
    if not u["can_export"]:
        bad("Export is switched off for your account. Ask your Admin.", 403)
    head, rows = playground.table(lid, body.get("rows"), u["email"])
    return workbook("My list", head, rows, "my-list.xlsx")


@app.post("/api/play/{lid}/main")
def play_to_main(lid: int, u=Depends(auth.admin)):
    """Open an own list for Check and save. Nothing is saved yet."""
    return playground.to_main(lid, u["email"])


@app.patch("/api/play/{lid}")
def play_rename(lid: int, body: dict = Body(...), u=Depends(auth.user)):
    return playground.rename(lid, body.get("name"), u["email"])


@app.delete("/api/play/{lid}")
def play_delete(lid: int, u=Depends(auth.user)):
    return playground.delete(lid, u["email"])


@app.patch("/api/play/{lid}/rows/{row}")
def play_change(lid: int, row: int, body: dict = Body(...), u=Depends(auth.user)):
    return playground.change(lid, row, body, u["email"])


@app.get("/api/admin/uploads")
def upload_history(u=Depends(auth.admin)):
    return upload.history()


@app.get("/api/admin")
def admin_page(u=Depends(auth.admin)):
    with read() as c:
        x = c.execute(f"""select (select coalesce(json_agg(json_build_object('email',email,'name',name,'role',role,'can_export',can_export,'active',active)
                                         order by email),'[]') from cbci.app_user) users,
            (select coalesce(json_agg(x order by x.id),'[]') from (select x.*, m.name, m.cin from cbci.conflict x
                join cbci.company m on m.id=x.company_id order by x.id limit 500) x) conflicts,
            (select count(*) from cbci.conflict) conflict_count,
            (select coalesce(json_object_agg(key, n),'{{}}') from (select x.key, count(*) n from cbci.company m, jsonb_each_text(m.custom) x
                where m.custom <> '{{}}' and x.value <> '' group by x.key) f) filled,
            {people.PAGE}, {data.COLUMNS} columns, {data.THRESHOLDS} thresholds""").fetchone()
    return {**x, "manage": auth.MANAGE, "thresholds": data.with_defaults(x["thresholds"]), "defaults": rules.DEFAULTS}


@app.post("/api/admin/people")
def add_person(body: dict = Body(...), u=Depends(auth.admin)):
    return people.add(body, u["email"])


@app.post("/api/admin/people/{what}")
def help_person(what: str, body: dict = Body(...), u=Depends(auth.admin)):
    email = str(body.get("email") or "").strip().lower()
    if what == "things":
        return people.things(email)
    if what == "password":
        return people.new_password(email, u["email"])
    if what == "delete":
        return people.delete(email, str(body.get("typed") or ""), u["email"])
    if what == "ignore":
        return people.ignore(email)
    bad("Not found", 404)


@app.post("/api/admin/users")
def save_user(body: dict = Body(...), u=Depends(auth.admin)):
    email = str(body.get("email", "")).strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        bad("Enter a valid email")
    role = "admin" if body.get("role") == "admin" else "member"
    active = bool(body.get("active", True))
    if email == u["email"] and (role != "admin" or not active):
        bad("You cannot remove your own Admin access")
    with tx() as c:
        c.execute("""insert into cbci.app_user(email,name,role,can_export,active) values(%s,%s,%s,%s,%s)
                     on conflict(email) do update set name=excluded.name, role=excluded.role,
                       can_export=excluded.can_export, active=excluded.active""",
                  (email, str(body.get("name") or "")[:80], role, bool(body.get("can_export")), active))
        if auth.MODE == "local" and body.get("password"):
            if len(str(body["password"])) < 8:
                bad("Password needs at least 8 characters")
            c.execute("update cbci.app_user set password_hash=%s where email=%s", (auth.hash_password(str(body["password"])), email))
    auth.forget_people()
    return {"ok": True}


@app.post("/api/admin/thresholds")
def save_thresholds(body: dict = Body(...), u=Depends(auth.admin)):
    try:
        t = {k: float(body[k]) for k in rules.DEFAULTS}
    except (KeyError, TypeError, ValueError):
        bad("Every threshold needs a number")
    with tx() as c:
        v = next_version(c)
        c.execute("insert into cbci.setting values('thresholds',%s) on conflict(key) do update set value=excluded.value", (Jsonb(t),))
        c.execute("insert into cbci.setting values('dataset_id',to_jsonb(md5(random()::text))) "
                  "on conflict(key) do update set value=excluded.value")
    data.invalidate()
    return {"ok": True}


def settle(c, x, use, v, u):
    # figures of one year go together: choosing for one chooses for the company's others too
    if x["field"] in load.FIGURES:
        rows = c.execute("select * from cbci.conflict where company_id=%s and field = any(%s)", (x["company_id"], list(load.FIGURES))).fetchall()
        if use == "file" and rows:
            c.execute("update cbci.company set overrides=array(select unnest(overrides) except select unnest(%s::text[])) where id=%s",
                      (list(load.FIGURES), x["company_id"]))
    else:
        rows = c.execute("select * from cbci.conflict where id=%s", (x["id"],)).fetchall()
    for r in rows:   # none left if an earlier one in the same group already settled it
        settle_one(c, r, use, v, u)


def settle_one(c, x, use, v, u):
    if use == "file":
        company_or_404(c, x["company_id"], lock=True)
        f, val = x["field"], x["file_value"]
        if f.startswith("custom."):   # a team column, asked about by a list
            c.execute("update cbci.company set custom=custom || jsonb_build_object(%s::text, %s::jsonb), version=%s where id=%s", (f[7:], Jsonb(val), v, x["company_id"]))
        else:
            c.execute(f'update cbci.company set "{f}"=%s, overrides=array_remove(overrides,%s), version=%s where id=%s', (val, f, v, x["company_id"]))
        c.execute("insert into cbci.history(company_id,field,old,new,user_email) values(%s,%s,%s,%s,%s)",
                  (x["company_id"], f, Jsonb(x["team_value"]), Jsonb(val), u["email"]))
    c.execute("delete from cbci.conflict where id=%s", (x["id"],))


@app.post("/api/admin/conflicts/{xid}")
def resolve(xid: int, body: dict = Body(...), u=Depends(auth.admin)):
    with tx() as c:
        v = next_version(c)
        x = c.execute("select * from cbci.conflict where id=%s", (xid,)).fetchone() or bad("Not found", 404)
        settle(c, x, body.get("use"), v, u)
    return {"ok": True}


@app.post("/api/admin/conflicts")
def resolve_many(body: dict = Body(...), u=Depends(auth.admin)):
    """The ones the Admin was looking at, together: all of them or none."""
    ids = [int(i) for i in body.get("ids", [])]
    if body.get("use") not in ("team", "file") or not ids:
        bad("Nothing to settle")
    with tx() as c:
        v = next_version(c)
        rows = c.execute("select * from cbci.conflict where id = any(%s) order by company_id, id", (ids,)).fetchall()
        for x in rows:
            settle(c, x, body["use"], v, u)
    return {"settled": len(rows)}


static = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web" / "dist"))
if static.exists():
    app.mount("/", StaticFiles(directory=static, html=True), name="web")
