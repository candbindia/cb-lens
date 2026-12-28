"""Load the Excel files into Postgres.
   python load.py [--check] --master MASTER.xlsx [--funding FUNDING.xlsx] [--ipo IPO.xlsx] [--codissia CODISSIA.xlsx] [--admin you@firm.com]
--check does the whole load, prints what would happen, then undoes it.
Re-running is safe: values your team edited are kept, and differences are listed for the Admin."""
import argparse, datetime as dt, json, re, uuid
from pathlib import Path
import openpyxl
import psycopg
from psycopg.types.json import Jsonb
from app.db import tx, next_version

DISTRICT_FIX = {"Nilgris": "Nilgiris", "Tiruchirapalli": "Tiruchirappalli", "Tirupathur": "Tirupattur"}
text = lambda v: None if v is None or str(v).strip() in ("", "-") else str(v).strip()
# cells that mean "nothing here"
EMPTY = {"", "-", "--", "na", "n/a", "nil", "none", "null", "not available", "#n/a"}
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%b %Y", "%b-%Y")


def blankish(v):
    return v is None or (isinstance(v, str) and v.strip().lower() in EMPTY)


def num(v):
    """A number, also when typed as text such as "1,234" or "₹ 5,000". Words like "12 Cr" are not guessed at."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    if not isinstance(v, str):
        return None
    t = re.sub(r"(?i)₹|\brs\.?|\binr\b|[,\s]", "", v)
    if re.fullmatch(r"\(\d+(\.\d+)?\)", t):
        t = "-" + t[1:-1]
    return float(t) if re.fullmatch(r"[+-]?(\d+(\.\d*)?|\.\d+)", t) else None


def date(v):
    """A date, also when typed as text (day before month) or left as Excel's day number."""
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return (dt.date(1899, 12, 30) + dt.timedelta(days=int(v))) if 20000 <= v <= 80000 else None
    if isinstance(v, str):
        for f in DATE_FORMATS:
            try:
                return dt.datetime.strptime(v.strip(), f).date()
            except ValueError:
                pass
    return None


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
FIGURES = ("revenue", "profit", "ebitda", "fin_date")   # all from the same year


def table(ws, key):
    """Rows as dicts, starting after the row that holds the column names."""
    head = None
    for number, r in enumerate(ws.iter_rows(values_only=True), 1):
        if head is None:
            if key in r:
                head = list(r)
            continue
        if any(v not in (None, "") for v in r):
            yield {**dict(zip(head, r)), "__row__": number}


def sheet_with(path, key, name=None):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for ws in ([wb[name]] if name else wb.worksheets):
        if any(key in r for r in ws.iter_rows(max_row=10, values_only=True)):
            return ws
    raise SystemExit(f"{path}: no sheet with a '{key}' column")


def unreadable(report, column, row, raw, convert):
    """Note a filled cell that will be loaded as blank."""
    if report is not None and convert in (num, date) and not blankish(raw) and convert(raw) is None:
        report.setdefault("unreadable", []).append((column, row, str(raw)[:30]))


def read_master(path, report=None):
    # the tab has been renamed between versions, so find it by its columns
    for row in table(sheet_with(path, "CIN / Entity ID"), "CIN / Entity ID"):
        rec = [fn(row[h]) for _, h, fn in FIELDS]
        rec[0] = (rec[0] or "").upper().replace(" ", "")
        why = ("no CIN" if not rec[0] else "no company name" if not rec[1]
               else None if CIN.match(rec[0]) or FOREIGN.match(rec[0]) else f"{rec[0]} is not a valid CIN")
        if why:
            if report is not None:
                report.setdefault("skipped", []).append(f"row {row['__row__']}: {why}")
            continue
        for _, h, fn in FIELDS:
            unreadable(report, h, row["__row__"], row[h], fn)
        yield rec


def load_master(c, path, say=print, report=None):
    q = lambda names: ",".join(f'"{n}"' for n in names)
    v = next_version(c)
    c.execute("create temp table incoming (like cbci.company including defaults) on commit drop")
    n = 0
    with c.cursor().copy(f"copy incoming ({q(COLS)}) from stdin") as cp:
        for rec in read_master(path, report):
            cp.write_row(rec)
            n += 1
    # a blank cell in the file keeps what we already have
    keep = ",".join(f'"{n}" = coalesce(nullif(i."{n}", \'{{}}\'), k."{n}")' if n in ("sectors", "subsectors")
                    else f'"{n}" = coalesce(i."{n}", k."{n}")' for n in COLS if n not in ("cin", *FIGURES))
    c.execute(f"update incoming i set {keep} from cbci.company k where k.cin = i.cin")
    # one year's figures belong together: keep the old ones only when the file has none at all
    old = ",".join(f"{n} = k.{n}" for n in FIGURES)
    none = " and ".join(f"i.{n} is null" for n in FIGURES)
    c.execute(f"update incoming i set {old} from cbci.company k where k.cin = i.cin and {none}")
    # where a company is listed twice, the later row wins
    latest = "(select distinct on (cin) * from incoming order by cin, id desc) i"
    if report is not None:
        report["duplicates"] = [f"CIN {r['cin']} appears {r['n']} times; the last row is used" for r in
                                c.execute("select cin, count(*) n from incoming group by cin having count(*) > 1")]
        # what would happen to figures already on record
        for col, header, fn in FIELDS:
            if fn not in (num, date):
                continue
            sharp = f"k.{col}<>0 and i.{col}<>0 and (abs(i.{col}/k.{col})>10 or abs(i.{col}/k.{col})<0.1)" if fn is num else "false"
            r = c.execute(f"""select count(*) filter (where k.{col} is not null and i.{col} is null) blanked,
                                     count(*) filter (where {sharp}) sharp
                              from cbci.company k join {latest} using (cin) where not '{col}' = any(k.overrides)""").fetchone()
            if r["blanked"]:
                report.setdefault("warnings", []).append(f"{header}: {r['blanked']:,} values you have now would become blank")
            if r["sharp"]:
                report.setdefault("warnings", []).append(f"{header}: {r['sharp']:,} values would change more than tenfold (check the units)")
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
    c.execute(f"insert into cbci.company ({q(COLS)},version) select distinct on (cin) {q(COLS)}, %s from incoming order by cin, id desc "
              f"on conflict (cin) do update set {sets}, source = 'master', version = excluded.version, updated_at = now()",
              [v] + [n for n in COLS if n != "cin"])
    conflicts = c.execute("select count(*) n from cbci.conflict").fetchone()["n"]
    say(f"master: {n} rows read, {conflicts} conflicts with team edits")


def norm(s):
    s = str(s).upper().replace("(P)", " PRIVATE ").replace("PVT", "PRIVATE").replace("LTD", "LIMITED")
    return re.sub("[^A-Z0-9]", "", s.replace("(I)", "INDIA").replace("&", "AND"))


def load_codissia(c, path, say=print):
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
    say(f"codissia: {n} rows, {linked} linked to the master database, {kept} kept team-edited figures")


CIN = re.compile(r"^([LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}|[A-Z]{3}-\d{4})$")
FOREIGN = re.compile(r"^F\d{5}$")   # a foreign company's number, such as F06162
NOT_EQUITY = re.compile(r"debt|grant", re.I)


def when(v):
    """A date, whether the cell holds a date or Excel's day number. Placeholder years are dropped."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        v = dt.datetime(1899, 12, 30) + dt.timedelta(days=v)
    d = date(v)
    return d if d and d.year >= 1980 else None


def insert(c, table_name, rows):
    if rows:
        cols = list(rows[0])
        with c.cursor() as cur:
            cur.executemany(f"insert into cbci.{table_name}({','.join(cols)}) values({','.join(['%s'] * len(cols))})",
                            [[r[k] for k in cols] for r in rows])


def by_name(c):
    names = {}
    for r in c.execute("select id, name from cbci.company"):
        names.setdefault(norm(r["name"]), []).append(r["id"])
    return lambda n: names[norm(n)][0] if n and len(names.get(norm(n), [])) == 1 else None


def entity_type(cin):
    if "-" in cin:
        return "Limited Liability Partnership"
    return {"PTC": "Private Limited Company", "PLC": "Public Limited Company", "OPC": "One Person Company"}.get(cin[12:15])


def set_equity(c, v):
    """Equity raised, shown and filtered on the company itself."""
    c.execute("update cbci.company set equity=null, version=%s where equity is not null", (v,))
    c.execute("""update cbci.company k set equity=f.total * 1e7, version=%s from
                   (select company_id, max(equity_cr) total from cbci.funded_company where company_id is not null group by company_id) f
                 where k.id=f.company_id and f.total is not null""", (v,))


def load_funding(c, path, say=print):
    companies = list(table(sheet_with(path, "CIN / Reg. ID", "Companies"), "CIN / Reg. ID"))
    rounds = list(table(sheet_with(path, "Round", "Funding Rounds"), "Round"))
    investors = list(table(sheet_with(path, "Investor", "Investors"), "Investor"))
    v = next_version(c)
    for t in ("investment", "funding_round", "funded_company"):
        c.execute(f"delete from cbci.{t}")
    ids = {r["cin"]: r["id"] for r in c.execute("select id, cin from cbci.company")}
    city_district = {r["city"].lower(): r["district"] for r in c.execute(
        "select city, mode() within group (order by district) district from cbci.company "
        "where city is not null and district is not null and source='master' group by city")}
    name_of = by_name(c)
    out, link, added, no_cin, bad_cin = [], {}, 0, 0, []
    for r in companies:
        name, legal = text(r["Company"]), text(r["Legal entity (India)"])
        if not name:
            continue
        cin = (text(r["CIN / Reg. ID"]) or "").upper()
        cid = ids.get(cin) if cin else None
        if not cid:
            cid = name_of(legal)
        if not cid:
            if not cin:
                no_cin += 1
            elif not CIN.match(cin):
                bad_cin.append(f"{name}: {cin}")
            else:
                city = text(r["City"])
                rupees = lambda key: None if num(r[key]) is None else num(r[key]) * 1e7
                cid = c.execute(
                    """insert into cbci.company(cin,name,entity_type,status,city,district,emails,sectors,revenue,ebitda,profit,
                                                fin_date,employees,website,tracxn_url,source,version)
                       values(%s,%s,%s,'Not known',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'funding',%s) returning id""",
                    (cin, (legal or name).upper(), entity_type(cin), city, city_district.get((city or "").lower()),
                     text(r["Email"]), tags(r["Sector"]), rupees("Revenue (INR Cr)"), rupees("EBITDA (INR Cr)"),
                     rupees("Net profit (INR Cr)"), when(r["Revenue as on"]), num(r["Employees"]), website(r["Website"]),
                     text(r["Tracxn profile"]), v)).fetchone()["id"]
                ids[cin] = cid
                added += 1
        link[name] = cid
        founded = text(r["Founded"])
        out.append({"company_id": cid, "name": name, "legal_name": legal, "cin": cin or None, "city": text(r["City"]),
                    "founded": int(float(founded)) if founded and founded.replace(".", "").isdigit() else None,
                    "stage": text(r["Stage"]), "sector": text(r["Sector"]), "description": text(r["Description"]),
                    "founders": text(r["Founders"]), "equity_cr": num(r["Total equity funding (INR Cr)"]),
                    "valuation_cr": num(r["Latest valuation (INR Cr)"]), "revenue_cr": num(r["Revenue (INR Cr)"]),
                    "revenue_on": when(r["Revenue as on"]), "ebitda_cr": num(r["EBITDA (INR Cr)"]),
                    "profit_cr": num(r["Net profit (INR Cr)"]), "employees": num(r["Employees"]), "score": num(r["Tracxn score"]),
                    "email": text(r["Email"]), "phone": text(r["Phone"]), "website": website(r["Website"]),
                    "tracxn_url": text(r["Tracxn profile"])})
    insert(c, "funded_company", out)
    insert(c, "funding_round", [
        {"company_id": link.get(text(r["Company"])), "company": text(r["Company"]), "on_date": when(r["Date"]), "round": text(r["Round"]),
         "equity": not NOT_EQUITY.search(text(r["Round"]) or ""), "amount_cr": num(r["Amount (INR Cr)"]),
         "amount_usd_mn": num(r["Amount (USD Mn)"]), "city": text(r["City"]), "sector": text(r["Sector"]),
         "investors": text(r["Investors"]), "pre_money_cr": num(r["Pre-money valuation (INR Cr)"]),
         "post_money_cr": num(r["Post-money valuation (INR Cr)"]), "revenue_multiple": num(r["Revenue multiple (x)"]),
         "facilitators": text(r["Facilitators"]), "source_link": text(r["Source link"])} for r in rounds if text(r["Company"])])
    insert(c, "investment", [
        {"investor": text(r["Investor"]), "type": text(r["Investor type"]), "kind": text(r["Individual / Organisation"]),
         "company": text(r["Company"]), "round": text(r["Round"]), "on_date": when(r["Date"]), "lead": text(r["Lead"]),
         "first_investment": text(r["First investment"])} for r in investors if text(r["Investor"]) and text(r["Company"])])
    set_equity(c, v)
    n = c.execute("select count(*) n from cbci.company where equity is not null").fetchone()["n"]
    say(f"funding: {len(rounds)} rounds, {len(out)} companies, {len(investors)} investor rows")
    say(f"         {added} companies added to the database, {n} companies now have an equity figure")
    say(f"         not added: {no_cin} with no CIN, {len(bad_cin)} with an ID that is not a CIN or LLPIN")
    for x in bad_cin[:10]:
        say("           " + x)


def load_ipo(c, path, say=print):
    name_of, out = by_name(c), []
    for board, tab in (("SME", "SME IPO"), ("Mainboard", "MAINBOARD IPO")):
        for r in table(sheet_with(path, "COMPANY", tab), "COMPANY"):
            if not text(r["COMPANY"]):
                continue
            out.append({"board": board, "company_id": name_of(r["COMPANY"]), "name": text(r["COMPANY"]), "listed_on": when(r["LISTING YR"]),
                        "location": text(r["LOCATION"]), "state": text(r["STATE"]), "sector": text(r["SECTOR"]),
                        "subsector": text(r["SUB SECTOR"]), "industry": text(r["APOLLO SECTOR"]), "issue_size_cr": num(r["IPO SIZE (CR)"]),
                        "pe": num(r["P/E RATIO"]), "exchange": text(r.get("EXCHANGE")), "merchant_banker": text(r["MERCHANT BANKER"])})
    c.execute("delete from cbci.ipo_listing")
    insert(c, "ipo_listing", out)
    for board in ("SME", "Mainboard"):
        rows = [x for x in out if x["board"] == board]
        say(f"ipo {board}: {len(rows)} listings, {sum(bool(x['company_id']) for x in rows)} linked by name, "
              f"{sum(x['listed_on'] is None for x in rows)} with no usable listing date")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--master")
    ap.add_argument("--funding")
    ap.add_argument("--ipo")
    ap.add_argument("--codissia")
    ap.add_argument("--admin", help="email of the first Admin")
    ap.add_argument("--check", action="store_true", help="show what would happen, change nothing")
    a = ap.parse_args()
    # one transaction: everything goes in, or nothing does
    with tx() as c:
        c.execute((Path(__file__).parent / "schema.sql").read_text(encoding="utf-8"))
        if a.admin:
            c.execute("insert into cbci.app_user(email,role,can_export) values(%s,'admin',true) "
                      "on conflict(email) do update set role='admin', active=true, can_export=true", (a.admin.lower(),))
        if a.master:
            load_master(c, a.master)
        if a.funding:
            load_funding(c, a.funding)
        if a.ipo:
            load_ipo(c, a.ipo)
        if a.codissia:
            load_codissia(c, a.codissia)
        if a.master or a.funding or a.ipo or a.codissia:
            c.execute("insert into cbci.setting values('dataset_id',%s) on conflict(key) do update set value=excluded.value",
                      (Jsonb(uuid.uuid4().hex),))
        if a.check:
            print("CHECK ONLY: nothing was saved. Run again without --check to load.")
            raise psycopg.Rollback()
