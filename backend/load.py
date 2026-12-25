"""Load the two Excel files into Postgres.
   python load.py --admin you@firm.com --master MASTER.xlsx [--codissia CODISSIA.xlsx]
Re-running is safe: values your team edited are kept, and differences are listed for the Admin."""
import argparse, datetime as dt, json, re, uuid
from pathlib import Path
import openpyxl
from psycopg.types.json import Jsonb
from app.db import tx, next_version

DISTRICT_FIX = {"Nilgris": "Nilgiris", "Tiruchirapalli": "Tiruchirappalli", "Tirupathur": "Tirupattur"}
text = lambda v: None if v is None or str(v).strip() in ("", "-") else str(v).strip()
num = lambda v: float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
date = lambda v: v.date() if isinstance(v, dt.datetime) else (v if isinstance(v, dt.date) else None)
tags = lambda v: list(dict.fromkeys(t.strip() for t in str(v or "").split(",") if t.strip()))

def website(v):
    v = text(v)
    return None if v is None or "@" in v else v

FIELDS = [("cin", "CIN / Entity ID", text), ("name", "Legal Entity Name", text), ("inc", "Incorporation Date", date),
          ("entity_type", "Entity Type", text), ("class", "Class", text), ("status", "Status at Registrar", text),
          ("district", "District", lambda v: DISTRICT_FIX.get(text(v), text(v))), ("city", "City", text),
          ("pin", "PIN Code", text), ("address", "Registered Address", text), ("emails", "Email(s)", text),
          ("listed", "Listed?", text), ("sectors", "Sector (Practice Area)", tags), ("subsectors", "Sub-sector (Feed)", tags),
          ("auth_cap", "Authorized Capital (INR)", num), ("cap", "Paid-up Capital (INR)", num),
          ("revenue", "Revenue (INR)", num), ("profit", "Net Profit (INR)", num), ("ebitda", "EBITDA (INR)", num),
          ("fin_date", "Financials As On", date), ("employees", "Employees", num), ("active_loans", "Active Loans", num),
          ("loans", "Loans Outstanding (INR)", num), ("rating", "Credit Rating", text),
          ("nic", "Industry Classification (NIC)", text), ("auditors", "Auditor(s)", text),
          ("website", "Website", website), ("tracxn_url", "Tracxn Profile", text)]
COLS = [f[0] for f in FIELDS]


def read_master(path):
    rows = openpyxl.load_workbook(path, read_only=True, data_only=True)["TN DATABASE"].iter_rows(values_only=True)
    head = None
    for r in rows:
        if head is None:
            if "CIN / Entity ID" in r:
                head = list(r)
            continue
        rec = [fn(r[head.index(h)]) for _, h, fn in FIELDS]
        if rec[0] and rec[1]:
            yield rec


def load_master(path):
    q = lambda names: ",".join(f'"{n}"' for n in names)
    with tx() as c:
        v = next_version(c)
        c.execute("create temp table incoming (like cbci.company including defaults) on commit drop")
        n = 0
        with c.cursor().copy(f"copy incoming ({q(COLS)}) from stdin") as cp:
            for rec in read_master(path):
                cp.write_row(rec)
                n += 1
        # remember where the file disagrees with something the team changed
        c.execute("delete from cbci.conflict")
        edited = c.execute("select id, cin, overrides from cbci.company where overrides <> '{}'").fetchall()
        for e in edited:
            new = c.execute("select to_jsonb(i) j from incoming i where cin=%s", (e["cin"],)).fetchone()
            old = c.execute("select to_jsonb(k) j from cbci.company k where id=%s", (e["id"],)).fetchone()["j"]
            for f in e["overrides"]:
                if new and f in COLS and new["j"].get(f) != old.get(f):
                    c.execute("insert into cbci.conflict(company_id,field,team_value,file_value) values(%s,%s,%s,%s)",
                              (e["id"], f, Jsonb(old.get(f)), Jsonb(new["j"].get(f))))
        sets = ",".join(f'"{n}" = case when %s = any(cbci.company.overrides) then cbci.company."{n}" else excluded."{n}" end'
                        for n in COLS if n != "cin")
        c.execute(f"insert into cbci.company ({q(COLS)},version) select distinct on (cin) {q(COLS)}, %s from incoming "
                  f"on conflict (cin) do update set {sets}, version = excluded.version, updated_at = now()",
                  [v] + [n for n in COLS if n != "cin"])
        c.execute("insert into cbci.setting values('dataset_id',%s) on conflict(key) do update set value=excluded.value",
                  (Jsonb(uuid.uuid4().hex),))
        conflicts = c.execute("select count(*) n from cbci.conflict").fetchone()["n"]
    print(f"master: {n} rows read, {conflicts} conflicts with team edits")


def norm(s):
    s = str(s).upper().replace("(P)", " PRIVATE ").replace("PVT", "PRIVATE").replace("LTD", "LIMITED")
    return re.sub("[^A-Z0-9]", "", s.replace("(I)", "INDIA").replace("&", "AND"))


def load_codissia(path):
    vals = openpyxl.load_workbook(path, data_only=True)
    forms = openpyxl.load_workbook(path)
    fin, finf, base = vals["CODISSIA FINANCIALS"], forms["CODISSIA FINANCIALS"], vals["CODISSIA"]
    contacts = {}
    for tab in ("SME", "MB"):
        s, on = vals[tab], False
        for r in s.iter_rows(values_only=True):
            if len(r) > 4 and r[1] == "Company" and r[2] == "Name":
                on = True
                continue
            if on and text(r[1]) and text(r[2]):
                item = {"name": text(r[2]), "email": text(r[3]), "linkedin": text(r[4])}
                lst = contacts.setdefault(norm(r[1]), [])
                if item not in lst:
                    lst.append(item)
    # CODISSIA tab column per metric: first of three year columns on the financials tab
    start = {"revenue": 5, "ebitda": 8, "pat": 11, "networth": 14, "nta": 17, "debt": 20}
    seen, n, linked, kept = {}, 0, 0, 0
    with tx() as c:
        v = next_version(c)
        names = {}
        for r in c.execute("select id, name from cbci.company"):
            names.setdefault(norm(r["name"]), []).append(r["id"])
        for r in range(4, fin.max_row + 1):
            name = text(fin.cell(r, 4).value)
            if not name:
                continue
            m = re.search(r"!C(\d+)", str(finf.cell(r, 4).value))
            src = int(m.group(1)) if m else None
            get = lambda col: base.cell(src, col).value if src else None
            data = {k: [num(fin.cell(r, col + i).value) for i in range(3)] for k, col in start.items()}
            entered = any(fin.cell(r, col).value not in (None, "") for col in range(5, 23))
            nm = norm(name)
            seen[nm] = seen.get(nm, 0) + 1
            key = f"{nm}#{seen[nm]}"
            cid = names[nm][0] if len(names.get(nm, [])) == 1 else None
            old = c.execute("select edited, company_id from cbci.codissia where key=%s", (key,)).fetchone()
            kept += bool(old and old["edited"])
            c.execute("""insert into cbci.codissia(key,company_id,name,sector,auditor,auditor_firm,address,
                   promoter_holding,shareholders,fin,entered,contacts,version)
                 values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                 on conflict(key) do update set company_id=coalesce(cbci.codissia.company_id, excluded.company_id),
                   sector=excluded.sector, auditor=excluded.auditor, auditor_firm=excluded.auditor_firm,
                   address=excluded.address, promoter_holding=excluded.promoter_holding, shareholders=excluded.shareholders,
                   fin=case when cbci.codissia.edited then cbci.codissia.fin else excluded.fin end,
                   entered=cbci.codissia.entered or excluded.entered, contacts=excluded.contacts, version=excluded.version""",
                      (key, cid, name, text(get(5)), text(get(6)), text(get(7)), text(get(8)), num(get(9)), num(get(10)),
                       Jsonb(data), entered, Jsonb(contacts.get(nm, [])), v))
            n += 1
            linked += bool(cid or (old and old["company_id"]))
        c.execute("update cbci.company set version=%s where id in (select company_id from cbci.codissia)", (v,))
    print(f"codissia: {n} rows, {linked} linked to the master database, {kept} kept team-edited figures")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--master")
    ap.add_argument("--codissia")
    ap.add_argument("--admin", help="email of the first Admin")
    a = ap.parse_args()
    with tx() as c:
        c.execute((Path(__file__).parent / "schema.sql").read_text(encoding="utf-8"))
        if a.admin:
            c.execute("insert into cbci.app_user(email,role,can_export) values(%s,'admin',true) "
                      "on conflict(email) do update set role='admin', active=true, can_export=true", (a.admin.lower(),))
    if a.master:
        load_master(a.master)
    if a.codissia:
        load_codissia(a.codissia)
