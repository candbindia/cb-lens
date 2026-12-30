"""The Upload screen: work out which file it is, show what it would change, then load it with the same code as load.py."""
import hashlib, io, os, secrets, tempfile, threading, time, uuid, zipfile

import openpyxl
import psycopg
from fastapi import HTTPException
from psycopg.types.json import Jsonb

import load
from .db import read, tx, next_version

MAX_BYTES = 100 * 1024 * 1024
KINDS = {"master": "Master database", "funding": "Funding rounds", "ipo": "SME and Mainboard IPO listings", "codissia": "CODISSIA workbook", "list": "Any other list"}
IPO_COLUMNS = ["COMPANY", "LISTING YR", "LOCATION", "STATE", "SECTOR", "SUB SECTOR", "APOLLO SECTOR", "IPO SIZE (CR)", "P/E RATIO", "MERCHANT BANKER"]
# sheet -> (the column that marks its heading row, the columns the loader reads)
SHEETS = {
    "funding": {
        "Companies": ("CIN / Reg. ID", ["Company", "Legal entity (India)", "CIN / Reg. ID", "City", "Founded", "Stage", "Sector", "Description",
                      "Founders", "Total equity funding (INR Cr)", "Latest valuation (INR Cr)", "Revenue (INR Cr)", "Revenue as on",
                      "EBITDA (INR Cr)", "Net profit (INR Cr)", "Employees", "Tracxn score", "Email", "Phone", "Website", "Tracxn profile"]),
        "Funding Rounds": ("Round", ["Date", "Company", "Round", "Amount (INR Cr)", "Amount (USD Mn)", "City", "Sector", "Investors",
                           "Pre-money valuation (INR Cr)", "Post-money valuation (INR Cr)", "Revenue multiple (x)", "Facilitators", "Source link"]),
        "Investors": ("Investor", ["Investor", "Investor type", "Individual / Organisation", "Company", "Round", "Date", "Lead", "First investment"])},
    "ipo": {"SME IPO": ("COMPANY", IPO_COLUMNS + ["EXCHANGE"]), "MAINBOARD IPO": ("COMPANY", IPO_COLUMNS)},
}
COUNTS = {
    "master": {"Companies": "select count(*) n from cbci.company",
               "Differences from your team's edits": "select count(*) n from cbci.conflict"},
    "funding": {"Companies": "select count(*) n from cbci.company",
                "Companies with an equity figure": "select count(*) n from cbci.company where equity is not null",
                "Funded companies": "select count(*) n from cbci.funded_company",
                "Funding rounds": "select count(*) n from cbci.funding_round",
                "Investor rows": "select count(*) n from cbci.investment"},
    "ipo": {"SME listings": "select count(*) n from cbci.ipo_listing where board='SME'",
            "Mainboard listings": "select count(*) n from cbci.ipo_listing where board='Mainboard'"},
    "codissia": {"CODISSIA companies": "select count(*) n from cbci.codissia",
                 "Matched to the master database": "select count(*) n from cbci.codissia where company_id is not null"},
}
LOADERS = {"master": load.load_master, "funding": load.load_funding, "ipo": load.load_ipo, "codissia": load.load_codissia}
pending: dict = {}           # token -> the file waiting for "Load"
busy = threading.Lock()      # one preview or load at a time


# tables a load empties and fills again
REPLACED = {"master": ["conflict"], "funding": ["investment", "funding_round", "funded_company"], "ipo": ["ipo_listing"], "codissia": [], "list": []}
# tables a load changes row by row
MERGED = {"master": ["company"], "funding": ["company"], "ipo": [], "codissia": ["company", "codissia"], "list": ["company"]}
# files that hold a whole list. "add" keeps the older rows, "replace" removes them.
LISTS = {"funding": ["funded_company", "funding_round", "investment"], "ipo": ["ipo_listing"]}
# what makes a row in the file the same row as one we have. The file's version wins.
SAME_ROW = {"ipo_listing": "{x}.board, lower(trim({x}.name))",
            "funded_company": "lower(trim({x}.name)), 1",
            "funding_round": "lower(trim({x}.company)), {x}.on_date, lower(trim({x}.round))",
            "investment": "lower(trim({x}.investor)), lower(trim({x}.company)), {x}.on_date, lower(trim({x}.round))"}
# typical sizes, to catch a file typed in different units
TYPICAL = {"ipo": {"IPO size": "select percentile_cont(0.5) within group (order by issue_size_cr) n from cbci.ipo_listing where issue_size_cr>0"},
           "funding": {"Funding round amount": "select percentile_cont(0.5) within group (order by amount_cr) n from cbci.funding_round where amount_cr>0",
                       "Equity raised": "select percentile_cont(0.5) within group (order by equity) n from cbci.company where equity>0"}}
NUMBERS = {("funding", "Companies"): ["Total equity funding (INR Cr)", "Latest valuation (INR Cr)", "Revenue (INR Cr)", "EBITDA (INR Cr)",
                                      "Net profit (INR Cr)", "Employees", "Tracxn score"],
           ("funding", "Funding Rounds"): ["Amount (INR Cr)", "Amount (USD Mn)", "Pre-money valuation (INR Cr)",
                                           "Post-money valuation (INR Cr)", "Revenue multiple (x)"],
           ("ipo", "SME IPO"): ["IPO SIZE (CR)", "P/E RATIO"], ("ipo", "MAINBOARD IPO"): ["IPO SIZE (CR)", "P/E RATIO"]}
DATES = {("funding", "Companies"): ["Revenue as on"], ("funding", "Funding Rounds"): ["Date"], ("funding", "Investors"): ["Date"],
         ("ipo", "SME IPO"): ["LISTING YR"], ("ipo", "MAINBOARD IPO"): ["LISTING YR"]}
# what makes two rows of a sheet the same thing
SAME = {("funding", "Companies"): ["Company"], ("funding", "Funding Rounds"): ["Company", "Date", "Round"],
        ("ipo", "SME IPO"): ["COMPANY"], ("ipo", "MAINBOARD IPO"): ["COMPANY"]}


def scan(kind, path, report):
    """Unreadable cells and repeated rows. The master file is checked while it is being read."""
    if kind == "master":
        return
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        if kind == "codissia":
            seen = {}
            for number, r in enumerate(wb["CODISSIA FINANCIALS"].iter_rows(min_row=4, values_only=True), 4):
                if len(r) < 4 or not load.text(r[3]):
                    continue
                seen.setdefault(load.norm(r[3]), []).append(number)
                for i, v in enumerate(r[4:22], 5):
                    load.unreadable(report, f"CODISSIA FINANCIALS column {openpyxl.utils.get_column_letter(i)}", number, v, load.num)
            report["duplicates"] = [f"A company appears on rows {', '.join(map(str, n))}; each is kept" for n in seen.values() if len(n) > 1]
            return
        for sheet, (key, _) in SHEETS[kind].items():
            seen = {}
            for row in load.table(wb[sheet], key):
                for h in NUMBERS.get((kind, sheet), []):
                    load.unreadable(report, f"{sheet}: {h}", row["__row__"], row[h], load.num)
                for h in DATES.get((kind, sheet), []):
                    load.unreadable(report, f"{sheet}: {h}", row["__row__"], row[h], load.date)
                if (kind, sheet) in SAME:
                    k = tuple(str(row[h]).strip().lower() for h in SAME[(kind, sheet)])
                    seen.setdefault(k, []).append((row["__row__"], str(row[SAME[(kind, sheet)][0]])))
            report.setdefault("duplicates", []).extend(
                f"{sheet}: {v[0][1]} is on rows {', '.join(str(n) for n, _ in v)}; each is kept" for v in seen.values() if len(v) > 1)
    finally:
        wb.close()


def warnings_from(report):
    out = list(report.get("warnings", []))
    skipped = report.get("skipped", [])
    if skipped:
        out.insert(0, f"{len(skipped):,} row(s) will not be loaded: {'; '.join(skipped[:10])}{'…' if len(skipped) > 10 else ''}")
    bad = report.get("unreadable", [])
    by_column = {}
    for column, row, raw in bad:
        by_column.setdefault(column, []).append(f"row {row} “{raw}”")
    for column, cells in by_column.items():
        out.append(f"{column}: {len(cells):,} cells cannot be read and will be blank ({', '.join(cells[:3])}{'…' if len(cells) > 3 else ''})")
    return out


def fail(msg, code=400):
    raise HTTPException(code, msg)


def detect(path):
    """Which of the four files this is, judged by its sheets and column names. Says what is missing."""
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except (zipfile.BadZipFile, KeyError, OSError, ValueError):
        fail("That is not an Excel .xlsx file")
    try:
        names = set(wb.sheetnames)
        if "CODISSIA FINANCIALS" in names:
            missing = [s for s in ("CODISSIA", "SME", "MB") if s not in names]
            if missing:
                fail("CODISSIA workbook: missing sheet " + ", ".join(missing))
            return "codissia"
        kind = "funding" if names & {"Companies", "Funding Rounds"} else "ipo" if names & {"SME IPO", "MAINBOARD IPO"} else None
        if kind:
            for sheet, (key, columns) in SHEETS[kind].items():
                if sheet not in names:
                    fail(f"{KINDS[kind]}: missing sheet “{sheet}”")
                check_sheet(wb[sheet], key, columns, f"{KINDS[kind]}, sheet “{sheet}”")
            return kind
        for ws in wb.worksheets:
            if any("CIN / Entity ID" in r for r in ws.iter_rows(max_row=10, values_only=True)):
                check_sheet(ws, "CIN / Entity ID", [h for _, h, _ in load.FIELDS], KINDS["master"])
                return "master"
        fail("This does not look like the master, funding, IPO or CODISSIA file. For any other list, use “Any other list” below.")
    finally:
        wb.close()


def known(blob):
    """The name of the kind if this is one of the four files, even one with a column missing. None for anything else."""
    if blob[:2] != b"PK":
        return None
    try:
        wb = openpyxl.load_workbook(io.BytesIO(blob), read_only=True, data_only=True)
    except Exception:
        return None
    try:
        names = set(wb.sheetnames)
        if "CODISSIA FINANCIALS" in names:
            return KINDS["codissia"]
        if {"Companies", "Funding Rounds"} <= names:
            return KINDS["funding"]
        if names & {"SME IPO", "MAINBOARD IPO"}:
            return KINDS["ipo"]
        need = {h for _, h, _ in load.FIELDS}
        return next((KINDS["master"] for ws in wb.worksheets if any(len(need & set(r)) > 15 for r in ws.iter_rows(max_row=10, values_only=True))), None)
    finally:
        wb.close()


def check_sheet(ws, key, columns, where):
    rows = ws.iter_rows(values_only=True)
    head = next((r for r in rows if key in r), None)
    if head is None:
        fail(f"{where}: missing column “{key}”")
    missing = [c for c in columns if c not in head]
    if missing:
        fail(f"{where}: missing column " + ", ".join(f"“{c}”" for c in missing))
    # an empty sheet would wipe what is already loaded
    if not any(any(v not in (None, "") for v in r) for r in rows):
        fail(f"{where}: has headings but no rows")


def missing(table):
    """SQL for the rows we had before the load that the file does not contain."""
    key = SAME_ROW[table]
    return (f"from old_{table} o where not exists (select 1 from new_{table} n "
            f"where ({key.format(x='n')}) is not distinct from ({key.format(x='o')}))")


def keep_older(c, kind):
    """Put back the rows the file does not mention, then redo what is worked out from the lists."""
    for t in LISTS[kind]:
        c.execute(f"insert into cbci.{t} select o.* {missing(t)}")
    if kind == "funding":
        c.execute("""update cbci.funding_round r set company_id = f.company_id from cbci.funded_company f
                     where r.company_id is null and f.company_id is not null and lower(trim(f.name)) = lower(trim(r.company))""")
        load.set_equity(c, next_version(c))


MONEY = {"auth_cap", "cap", "revenue", "profit", "ebitda", "loans", "equity"}
LABELS = {**{col: header.replace(" (INR)", "") for col, header, _ in load.FIELDS}, "equity": "Equity raised"}
SHOWN = 100   # rows listed under each heading


def cell(col, v):
    if v is None or v == []:
        return "blank"
    return {"money": v} if col in MONEY else ", ".join(v) if isinstance(v, list) else str(v)


def details(c, kind, mode):
    """What the load does, row by row: new, changed, and not in the file."""
    out = []

    def add(label, columns, count, rows, note=""):
        if count:
            out.append({"label": label, "columns": columns, "count": count, "rows": rows, "note": note})

    number = lambda sql: c.execute("select count(*) n " + sql).fetchone()["n"]
    new = "from cbci.company k left join snap_company s using (id) where s.id is null"
    if "company" in MERGED[kind]:
        add("New companies", ["Company", "CIN", "District"], number(new),
            [[r["name"], r["cin"], r["district"] or "n/a"] for r in c.execute(f"select k.name, k.cin, k.district {new} order by k.name limit {SHOWN}")])
        cols = [f for f in LABELS if f != "cin"]
        differs = " or ".join(f'k."{f}" is distinct from s."{f}"' for f in cols)
        both = "from cbci.company k join snap_company s using (id)"
        per = c.execute("select count(*) filter (where " + differs + ") total, " + ", ".join(
            f'count(*) filter (where k."{f}" is distinct from s."{f}") "{f}"' for f in cols) + " " + both).fetchone()
        rows = []
        for r in c.execute(f"select k.name, to_jsonb(s) a, to_jsonb(k) b {both} where {differs} order by k.name limit {SHOWN}"):
            rows += [[r["name"], LABELS[f], cell(f, r["a"][f]), cell(f, r["b"][f])] for f in cols if r["a"][f] != r["b"][f]]
        fields = sorted(((per[f], LABELS[f]) for f in cols if per[f]), reverse=True)
        add("Changed companies", ["Company", "Field", "Now", "After loading"], per["total"], rows[:SHOWN],
            ", ".join(f"{label} {n:,}" for n, label in fields))
    if kind == "master":
        gone = "from cbci.company k where source='master' and not exists (select 1 from incoming i where i.cin=k.cin)"
        add("Not in this file", ["Company", "CIN"], number(gone),
            [[r["name"], r["cin"]] for r in c.execute(f"select k.name, k.cin {gone} order by k.name limit {SHOWN}")],
            "These stay as they are. An upload never deletes a company.")
    show = {"ipo_listing": ("listings", ["Company", "Board", "Listed on"], "name, board, listed_on"),
            "funding_round": ("funding rounds", ["Company", "Round", "Date"], "company, round, on_date")}
    for t in LISTS.get(kind, []):
        if t not in show:
            continue
        what, columns, fields = show[t]
        take = lambda sql: [[str(v) if v is not None else "n/a" for v in r.values()] for r in
                            c.execute(f"select {', '.join('o.' + f.strip() for f in fields.split(','))} {sql} limit {SHOWN}")]
        key = SAME_ROW[t]
        fresh = (f"from new_{t} o where not exists (select 1 from old_{t} n "
                 f"where ({key.format(x='n')}) is not distinct from ({key.format(x='o')}))")
        add(f"New {what}", columns, number(fresh), take(fresh))
        # the same row, with something in it different
        same = f"({key.format(x='n')}) is not distinct from ({key.format(x='o')})"
        body = lambda x: f"to_jsonb({x}) - 'id' - 'company_id'"
        edited = (f"from new_{t} o where exists (select 1 from old_{t} n where {same}) and not exists "
                  f"(select 1 from old_{t} n where {same} and {body('n')} = {body('o')})")
        add(f"Changed {what}", columns, number(edited), take(edited))
        add(f"Older {what} not in this file", columns, number(missing(t)), take(missing(t)),
            "These are kept." if mode == "add" else "These will be removed.")
    return out


def run(kind, path, save, who="", filename="", file_hash="", mode="add"):
    """Load inside one transaction, then keep it or throw it away."""
    notes, out, report = [], {}, {}
    try:
        scan(kind, path, report)
        with tx() as c:
            c.execute("set local lock_timeout = '30s'")
            next_version(c)   # hold back team edits, so none lands between "before" and "after"
            count = lambda: {k: c.execute(q).fetchone()["n"] for k, q in COUNTS[kind].items()}
            typical = lambda: {k: c.execute(q).fetchone()["n"] for k, q in TYPICAL.get(kind, {}).items()}
            before, usual, replaced = count(), typical(), {}
            for t in MERGED[kind]:
                c.execute(f"create temp table snap_{t} on commit drop as select * from cbci.{t}")
            for t in LISTS.get(kind, []):
                c.execute(f"create temp table old_{t} on commit drop as select * from cbci.{t}")
            if save:
                for t in REPLACED[kind]:
                    replaced[t] = c.execute(f"select coalesce(jsonb_agg(to_jsonb(x)), '[]') j from cbci.{t} x").fetchone()["j"]
            extra = {"report": report} if kind == "master" else {}
            LOADERS[kind](c, path, say=notes.append, **extra)
            for t in LISTS.get(kind, []):
                c.execute(f"create temp table new_{t} on commit drop as select * from cbci.{t}")
            if kind in LISTS and mode == "add":
                keep_older(c, kind)
            after = count()
            for k, v in typical().items():
                if usual[k] and v and not 0.1 <= v / usual[k] <= 10:
                    report.setdefault("warnings", []).append(f"{k}: the typical value changes more than tenfold (check the units)")
            warnings = warnings_from(report)
            seen = c.execute("select who, at from cbci.upload where file_hash=%s and undone_at is null order by id desc limit 1",
                             (file_hash,)).fetchone()
            out = {"kind": kind, "label": KINDS[kind], "notes": [n.strip() for n in notes],
                   "counts": [{"what": k, "before": before[k], "after": after[k]} for k in after],
                   "warnings": warnings, "duplicates": report.get("duplicates", [])[:20],
                   "duplicate_count": len(report.get("duplicates", [])),
                   "seen": seen and {"who": seen["who"], "at": seen["at"].isoformat()},
                   "mode": mode if kind in LISTS else None}
            if not save:
                out["details"] = details(c, kind, mode)
                raise psycopg.Rollback()
            dataset = uuid.uuid4().hex
            c.execute("insert into cbci.setting values('dataset_id',%s) on conflict(key) do update set value=excluded.value", (Jsonb(dataset),))
            # only the latest upload can be undone
            c.execute("delete from cbci.undo_row")
            c.execute("update cbci.upload set replaced=null where replaced is not null")
            uid = c.execute("insert into cbci.upload(who,kind,filename,summary,file_hash,dataset_id,replaced) "
                            "values(%s,%s,%s,%s,%s,%s,%s) returning id",
                            (who, kind, filename, Jsonb(out), file_hash, dataset, Jsonb(replaced))).fetchone()["id"]
            for t in MERGED[kind]:
                c.execute(f"""insert into cbci.undo_row(upload_id,tbl,row_id,before,after)
                              select %s, '{t}', k.id, case when s.id is null then null else to_jsonb(s) end, to_jsonb(k)
                              from cbci.{t} k left join snap_{t} s on s.id = k.id
                              where s.id is null or (to_jsonb(s) - 'version' - 'updated_at') is distinct from (to_jsonb(k) - 'version' - 'updated_at')""",
                          (uid,))
    except psycopg.errors.LockNotAvailable:
        fail("Someone else is saving a change. Try again in a moment.", 409)
    except (Exception, SystemExit) as e:
        if isinstance(e, HTTPException):
            raise
        fail(f"The file could not be read: {e}")
    return out


SKIP = ("version", "updated_at")


def put_back(c, t, uid, version):
    """Restore one table's rows to how they were, leaving anything the team has changed since."""
    rows = c.execute("select row_id, before, after from cbci.undo_row where upload_id=%s and tbl=%s", (uid, t)).fetchall()
    if not rows:
        return 0, []
    ids = [r["row_id"] for r in rows]
    now = {r["id"]: r["j"] for r in c.execute(f"select id, to_jsonb(x) j from cbci.{t} x where id = any(%s) for update", (ids,))}
    used = set()
    if t == "company":
        used = {r["company_id"] for r in c.execute(
            "select company_id from cbci.history where company_id = any(%s) union select company_id from cbci.codissia where company_id = any(%s)",
            (ids, ids))}
    changes, gone, kept_rows, kept_values = {}, [], [], 0
    for r in rows:
        cur, before, after = now.get(r["row_id"]), r["before"], r["after"]
        if cur is None:
            continue
        if before is None:   # added by the upload
            untouched = all(cur[k] == v for k, v in after.items() if k not in SKIP)
            if untouched and r["row_id"] not in used:
                gone.append(r["row_id"])
            else:
                kept_rows.append(cur["name"])
            continue
        fields = []
        for k in after:
            if k in SKIP or before.get(k) == after[k]:
                continue
            if k == "custom":   # team columns one by one, so a note typed since doesn't hold back the others
                custom = dict(cur[k])
                for key in {*before[k], *after[k]}:
                    if before[k].get(key) == after[k].get(key):
                        continue
                    if custom.get(key) != after[k].get(key):
                        kept_values += 1
                    elif key in before[k]:
                        custom[key] = before[k][key]
                    else:
                        custom.pop(key, None)
                before = {**before, k: custom}
                fields.append(k)
                continue
            edited = cur[k] != after[k] or (k in cur.get("overrides", []) and k not in before.get("overrides", []))
            if edited:
                kept_values += 1
            else:
                fields.append(k)
        if fields:
            changes.setdefault(tuple(fields), []).append((Jsonb(before), version, r["row_id"]))
    with c.cursor() as cur:
        for fields, values in changes.items():
            sets = ", ".join(f'"{f}" = r."{f}"' for f in fields)
            cur.executemany(f"update cbci.{t} k set {sets}, version = %s from jsonb_populate_record(null::cbci.{t}, %s) r where k.id = %s",
                            [(ver, old, i) for old, ver, i in values])
    if gone:
        c.execute(f"delete from cbci.{t} where id = any(%s)", (gone,))
    return kept_values, kept_rows


def latest(c):
    """The newest upload, and whether it can still be undone."""
    u = c.execute("select id, kind, filename, dataset_id, undone_at from cbci.upload order by id desc limit 1").fetchone()
    now = c.execute("select value from cbci.setting where key='dataset_id'").fetchone()
    # a load made some other way (load.py) changes dataset_id, and undoing past it would mix the two
    ok = bool(u and not u["undone_at"] and now and u["dataset_id"] == now["value"])
    return u, ok


def undo(uid, who):
    if not busy.acquire(blocking=False):
        fail("Another file is being checked or loaded. Try again in a minute.", 409)
    try:
        with tx() as c:
            c.execute("set local lock_timeout = '30s'")
            version = next_version(c)
            u, ok = latest(c)
            if not ok or u["id"] != uid:
                fail("That upload can no longer be undone.", 409)
            kind = u["kind"]
            old = c.execute("select replaced from cbci.upload where id=%s", (uid,)).fetchone()["replaced"] or {}
            for t in REPLACED[kind]:   # emptied first, so added companies can be removed
                c.execute(f"delete from cbci.{t}")
            if kind == "list":
                from .saving import undo_clashes
                undo_clashes(c, old)
            kept_values, kept_rows = 0, []
            for t in sorted(MERGED[kind], key=lambda t: t != "codissia"):   # codissia rows point at companies
                values, rows = put_back(c, t, uid, version)
                kept_values += values
                kept_rows += rows
            for t in reversed(REPLACED[kind]):
                c.execute(f"insert into cbci.{t} select * from jsonb_populate_recordset(null::cbci.{t}, %s)", (Jsonb(old.get(t, [])),))
            c.execute("update cbci.setting set value=%s where key='dataset_id'", (Jsonb(uuid.uuid4().hex),))
            c.execute("update cbci.upload set undone_at=now(), replaced=null, summary = summary || %s where id=%s",
                      (Jsonb({"undone_by": who}), uid))
            c.execute("delete from cbci.undo_row")
        return {"filename": u["filename"], "kept_values": kept_values, "kept_rows": kept_rows[:20], "kept_row_count": len(kept_rows)}
    except psycopg.errors.LockNotAvailable:
        fail("Someone else is saving a change. Try again in a moment.", 409)
    finally:
        busy.release()


def drop(token, who=None):
    item = pending.get(token)
    if item and who in (None, item["who"]):
        pending.pop(token, None)
        if os.path.exists(item["path"]):
            os.remove(item["path"])


def preview(blob, filename, who):
    # one waiting file per person, and none older than half an hour
    for t, item in list(pending.items()):
        if item["who"] == who or time.time() - item["at"] > 1800:
            drop(t)
    if not busy.acquire(blocking=False):
        fail("Another file is being checked or loaded. Try again in a minute.", 409)
    fd, path = tempfile.mkstemp(suffix=".xlsx")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(blob)
        kind = detect(path)
        file_hash = hashlib.sha256(blob).hexdigest()
        out = run(kind, path, save=False, file_hash=file_hash)
        token = secrets.token_urlsafe(16)
        pending[token] = {"hash": file_hash, "path": path, "kind": kind, "name": filename[:200], "who": who, "at": time.time(), "mode": "add"}
        return {**out, "token": token, "filename": filename[:200]}
    except BaseException:
        os.remove(path)
        raise
    finally:
        busy.release()


def waiting(token, who):
    item = pending.get(token)
    if not item or item["who"] != who:
        fail("That preview has expired. Choose the file again.", 404)
    return item


def recheck(token, who, mode):
    """Preview the waiting file again, this time adding to the list or replacing it."""
    item = waiting(token, who)
    if mode not in ("add", "replace"):
        fail("Choose add or replace")
    if not busy.acquire(blocking=False):
        fail("Another file is being checked or loaded. Try again in a minute.", 409)
    try:
        out = run(item["kind"], item["path"], save=False, file_hash=item["hash"], mode=mode)
        item["mode"] = mode
        return {**out, "token": token, "filename": item["name"]}
    finally:
        busy.release()


def apply(token, who):
    item = waiting(token, who)
    if not busy.acquire(blocking=False):
        fail("Another file is being checked or loaded. Try again in a minute.", 409)
    try:
        out = run(item["kind"], item["path"], save=True, who=who, filename=item["name"], file_hash=item["hash"], mode=item["mode"])
        drop(token)
        return out
    finally:
        busy.release()


def history():
    with read() as c:
        rows = c.execute("select id,at,who,kind,filename,summary,undone_at from cbci.upload order by id desc limit 20").fetchall()
        u, ok = latest(c)
    return [{**r, "at": r["at"].isoformat(), "undone_at": r["undone_at"] and r["undone_at"].isoformat(),
             "can_undo": bool(ok and r["id"] == u["id"])} for r in rows]
