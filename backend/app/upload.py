"""The Upload screen: work out which file it is, show what it would change, then load it with the same code as load.py."""
import os, secrets, tempfile, threading, time, uuid, zipfile

import openpyxl
import psycopg
from fastapi import HTTPException
from psycopg.types.json import Jsonb

import load
from .db import tx

MAX_BYTES = 100 * 1024 * 1024
KINDS = {"master": "Master database", "funding": "Funding rounds", "ipo": "SME and Mainboard IPO listings", "codissia": "CODISSIA workbook"}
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
        fail("This does not look like the master, funding, IPO or CODISSIA file")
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


def run(kind, path, save, who="", filename=""):
    """Load inside one transaction, then keep it or throw it away."""
    notes, out = [], {}
    try:
        with tx() as c:
            c.execute("set local lock_timeout = '30s'")
            count = lambda: {k: c.execute(q).fetchone()["n"] for k, q in COUNTS[kind].items()}
            before = count()
            LOADERS[kind](c, path, say=notes.append)
            after = count()
            out = {"kind": kind, "label": KINDS[kind], "notes": [n.strip() for n in notes],
                   "counts": [{"what": k, "before": before[k], "after": after[k]} for k in after]}
            if not save:
                raise psycopg.Rollback()
            c.execute("insert into cbci.setting values('dataset_id',%s) on conflict(key) do update set value=excluded.value",
                      (Jsonb(uuid.uuid4().hex),))
            c.execute("insert into cbci.upload(who,kind,filename,summary) values(%s,%s,%s,%s)", (who, kind, filename, Jsonb(out)))
    except psycopg.errors.LockNotAvailable:
        fail("Someone else is saving a change. Try again in a moment.", 409)
    except (Exception, SystemExit) as e:
        if isinstance(e, HTTPException):
            raise
        fail(f"The file could not be read: {e}")
    return out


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
        out = run(kind, path, save=False)
        token = secrets.token_urlsafe(16)
        pending[token] = {"path": path, "kind": kind, "name": filename[:200], "who": who, "at": time.time()}
        return {**out, "token": token, "filename": filename[:200]}
    except BaseException:
        os.remove(path)
        raise
    finally:
        busy.release()


def apply(token, who):
    item = pending.get(token)
    if not item or item["who"] != who:
        fail("That preview has expired. Choose the file again.", 404)
    if not busy.acquire(blocking=False):
        fail("Another file is being checked or loaded. Try again in a minute.", 409)
    try:
        out = run(item["kind"], item["path"], save=True, who=who, filename=item["name"])
        drop(token)
        return out
    finally:
        busy.release()


def history():
    with tx() as c:
        rows = c.execute("select id,at,who,kind,filename,summary from cbci.upload order by id desc limit 20").fetchall()
    return [{**r, "at": r["at"].isoformat()} for r in rows]
