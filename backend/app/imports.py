"""Import any list, first part: open a file, match its columns to ours, and show how each value will be read.
Nothing is saved here. The rule: flexible about layout, strict about meaning, and never guess silently."""
import csv, datetime as dt, difflib, hashlib, io, re, secrets, statistics, threading, time, zipfile
from collections import Counter

import openpyxl
from fastapi import HTTPException

import load
from .db import read as looking

MAX_BYTES, MAX_ROWS, MAX_COLUMNS, KEEP_FOR = 20 * 1024 * 1024, 20_000, 60, 2 * 3600
pending: dict = {}   # who -> the file they are matching; one each, forgotten after two hours
_lock = threading.Lock()

# field -> (what we call it, kind)
FIELDS = {"name": ("Company name", "name"), "cin": ("CIN", "cin"), "district": ("District", "district"), "city": ("City", "text"),
          "pin": ("PIN code", "pin"), "address": ("Address", "text"), "emails": ("Company email", "email"), "website": ("Website", "website"),
          "sectors": ("Sector", "sectors"), "status": ("Status at registrar", "status"), "entity_type": ("Entity type", "entity_type"),
          "inc": ("Year started", "started"), "revenue": ("Revenue", "money"), "profit": ("Net profit", "money"), "ebitda": ("EBITDA", "money"),
          "fin_date": ("Year of figures", "finyear"), "cap": ("Paid-up capital", "money"), "employees": ("Employees", "number")}
YEARLY = ("revenue", "profit", "ebitda")
UNITS = {1: "₹", 1e3: "₹ thousand", 1e5: "₹ lakh", 1e6: "₹ million", 1e7: "₹ crore"}

# headings people use. The first list is certain, the second is worth a look
SURE = {"name": "company name|company|name of company|name of the company|firm|firm name|legal entity name|legal name|company legal name|organisation|organization|organisation name|organization name|business name|name of the firm|name of firm|entity name",
        "cin": "cin|cin no|cin number|cin / entity id|corporate identification number|company cin|llpin",
        "district": "district|district name", "city": "city|town|city / town", "pin": "pin|pin code|pincode|postal code|zip|zip code",
        "address": "address|registered address|office address|company address|full address", "emails": "company email|email|e mail|email id|e mail id|email address|mail id|mail|company mail|company email id",
        "website": "website|web site|url|company website|web", "sectors": "sector|industry sector|sector name", "status": "status at registrar|company status|roc status",
        "entity_type": "entity type|company type|type of company|constitution", "inc": "year started|incorporation date|date of incorporation|year of incorporation|established|year established|founded|founded year|year of establishment",
        "revenue": "revenue|turnover|annual turnover|annual revenue|total revenue|sales turnover|revenue from operations", "profit": "net profit|pat|profit after tax|net profit after tax",
        "ebitda": "ebitda", "fin_date": "year of figures|financial year|fy|financials as on|figures as on", "cap": "paid up capital|paid-up capital|paidup capital",
        "employees": "employees|no of employees|number of employees|employee count|headcount|staff strength"}
MAYBE = {"name": "name|party name|customer name|client name|client|customer|exhibitor|exhibitor name|member name|unit name|vendor|supplier", "district": "place|location|region|area|native", "city": "city town",
         "sectors": "industry|segment|line of business|nature of business|category", "status": "status", "revenue": "sales|total income|income", "profit": "profit|net income", "cap": "capital|share capital",
         "inc": "started|start year|since|year", "website": "site|link", "address": "office|registered office"}
plain = lambda s: re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()
WORDS = {plain(w): (f, sure) for table, sure in ((MAYBE, False), (SURE, True)) for f, words in table.items() for w in words.split("|")}

# other spellings of the same district. Towns are not here: a town is not its district
SPELLINGS = {"kovai": "Coimbatore", "cbe": "Coimbatore", "coimbatore dt": "Coimbatore", "trichy": "Tiruchirappalli", "tiruchi": "Tiruchirappalli", "trichirappalli": "Tiruchirappalli",
             "tiruchirapalli": "Tiruchirappalli", "trichinopoly": "Tiruchirappalli", "madras": "Chennai", "tuticorin": "Thoothukudi", "thoothukkudi": "Thoothukudi", "tanjore": "Thanjavur", "tanjavur": "Thanjavur",
             "nellai": "Tirunelveli", "thirunelveli": "Tirunelveli", "the nilgiris": "Nilgiris", "nilgris": "Nilgiris", "kancheepuram": "Kanchipuram", "kanchi": "Kanchipuram", "tiruvallur": "Thiruvallur",
             "tiruvarur": "Thiruvarur", "villupuram": "Viluppuram", "vilupuram": "Viluppuram", "sivagangai": "Sivaganga", "kanniyakumari": "Kanyakumari", "ramnad": "Ramanathapuram", "tirupur": "Tiruppur", "thiruppur": "Tiruppur",
             "thirupur": "Tiruppur", "thiruvannamalai": "Tiruvannamalai", "tirupathur": "Tirupattur", "thirupathur": "Tirupattur", "chengalpet": "Chengalpattu", "chingleput": "Chengalpattu", "nagapatnam": "Nagapattinam",
             "mayiladudurai": "Mayiladuthurai", "pudukottai": "Pudukkottai", "virudunagar": "Virudhunagar", "krishnagri": "Krishnagiri", "dindugal": "Dindigul"}
NOT_OURS = {"tirupati", "tirupathi"}   # in Andhra Pradesh, but one letter away from Tirupattur
TYPES = {"private limited": "Private Limited Company", "pvt ltd": "Private Limited Company", "private": "Private Limited Company", "private ltd": "Private Limited Company", "private company": "Private Limited Company",
         "public limited": "Public Limited Company", "public ltd": "Public Limited Company", "public": "Public Limited Company", "public company": "Public Limited Company", "llp": "Limited Liability Partnership", "opc": "One Person Company"}
STATUSES = {"struck off": "Strike off", "strike off": "Strike off"}

UNIT_WORDS = [(1e7, r"crores?|crs?"), (1e5, r"lakhs?|lacs?|lks?"), (1e6, r"millions?|mn|mio"), (1e3, r"thousands?")]
OTHER_MONEY = re.compile(r"\$|€|£|\b(usd|eur|gbp|aed|dollars?|euros?)\b", re.I)
MAIL = re.compile(r"^[^@\s,;]+@[^@\s,;]+\.[a-z]{2,}$", re.I)
MONTH_ONLY = re.compile(r"^[a-z]{3,9}[\s\-'/]*(\d{4}|\d{2})$", re.I)


def fail(msg, code=400):
    raise HTTPException(code, msg)


# ---------- opening the file ----------
def as_text(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if isinstance(v, (dt.datetime, dt.date)):
        return v.strftime("%d %b %Y")
    return re.sub(r"\s+", " ", str(v)).strip()


def blank(v):
    return load.blankish(v) or as_text(v) == ""


def grid(blob, sheet=None):
    """The sheets of a file, and the rows of one of them."""
    if blob[:4] == b"\xd0\xcf\x11\xe0":
        fail("This is an old .xls file, or one with a password. Open it in Excel, save it as .xlsx without a password, and choose it again.")
    if blob[:2] != b"PK":
        return ["CSV"], "CSV", csv_rows(blob)
    try:
        if sum(i.file_size for i in zipfile.ZipFile(io.BytesIO(blob)).infolist()) > 300 * 1024 * 1024:
            fail("That file is too large once opened. Save only the sheet you need as a new file.")
        wb = openpyxl.load_workbook(io.BytesIO(blob), read_only=True, data_only=True)
    except (zipfile.BadZipFile, KeyError, OSError, ValueError, TypeError):
        fail("That is not an Excel or CSV file")
    try:
        # a sheet the author hid isn't offered, unless nothing else is there
        sheets = [s for s in wb.worksheets if s.sheet_state == "visible"] or wb.worksheets
        if not sheets:
            fail("That file has no sheets with rows")
        for s in sheets:
            s.reset_dimensions()   # some programs write a wrong size, which would hide rows
        if sheet is None:          # the one with the most rows near the top is nearly always the list
            sheet = max(sheets, key=lambda s: sum(sum(not blank(v) for v in r) > 1 for r in s.iter_rows(max_row=200, values_only=True))).title
        chosen = next((s for s in sheets if s.title == sheet), None) or fail("That sheet is not in the file")
        return [s.title for s in sheets], sheet, capped(chosen.iter_rows(values_only=True))
    finally:
        wb.close()


def capped(rows):
    out = []
    for r in rows:
        if len(out) > MAX_ROWS + 50:
            fail(f"That sheet has more than {MAX_ROWS:,} rows. Split it into smaller files.")
        out.append(tuple(r))
    while out and all(blank(v) for v in out[-1]):
        out.pop()
    return out


def csv_rows(blob):
    if b"\x00" in blob[:2000] and blob[:2] not in (b"\xff\xfe", b"\xfe\xff"):
        fail("That is not an Excel or CSV file")
    for code in (("utf-16",) if blob[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252", "latin-1")):
        try:
            text = blob.decode(code)
            break
        except UnicodeDecodeError:
            pass
    else:
        fail("That is not an Excel or CSV file")
    # the separator that splits the first lines most evenly
    first = [l for l in text.splitlines()[:20] if l.strip()]
    sep = max(",;\t|", key=lambda s: (min((len(next(csv.reader([l], delimiter=s))) for l in first), default=0), sum(l.count(s) for l in first)))
    try:
        return capped(csv.reader(io.StringIO(text, newline=""), delimiter=sep))
    except csv.Error:
        fail("That CSV file could not be read. Open it in Excel and save it as .xlsx.")


# ---------- headings ----------
def fin_year(s):
    """The year a financial year ends in: FY26, FY 2025-26, 2025-26 and March 2026 are all 2026."""
    s, full = str(s), lambda y: int(y) + 2000 if len(y) == 2 else int(y)
    m = re.search(r"(?i)\bf\.?y\.?\s*[-']?\s*(\d{4}|\d{2})(?:\s*[-–/]\s*(\d{4}|\d{2}))?(?!\d)", s) or re.search(r"(?<!\d)(20\d\d)\s*[-–/]\s*(\d{4}|\d{2})(?!\d)", s)
    if m:
        a, b = full(m[1]), m[2] and full(m[2])
        return (b if b == a + 1 else None) if b else a
    m = re.search(r"(?<!\d)(20\d\d)(?!\d)", s)
    return int(m[1]) if m else None


def unit_of(s):
    """The unit written in a heading or beside a number, if there is one."""
    s = re.sub(r"['’]000s?|(?<![\d,.])000s\b", " thousand ", str(s).lower())
    for size, words in UNIT_WORDS:
        if re.search(rf"(?<![a-z])(?:{words})(?![a-z])", s):
            return size
    return None


def bare(h):
    """A heading without its unit, year and currency: “Turnover FY25 (Rs. in Lakhs)” is “turnover”."""
    s = re.sub(r"(?i)\bf\.?y\.?\s*[-']?\s*\d{2,4}(\s*[-–/]\s*\d{2,4})?|(?<!\d)20\d\d(\s*[-–/]\s*\d{2,4})?(?!\d)|₹|\$|€|'000", " ", str(h))
    s = re.sub(r"(?i)\b(rs|inr|usd|rupees|crores?|crs?|lakhs?|lacs?|lks?|millions?|mn|thousands?|in|latest|as on|march|mar)\b\.?", " ", s)
    return plain(s) or plain(h)


def heading_row(rows):
    """Which row holds the column names, counted from 1. 0 when there is none."""
    best, score = 0, 0
    for i, r in enumerate(rows[:15], 1):
        cells = [as_text(v) for v in r if not blank(v)]
        if not cells or (len(cells) < 2 and max(sum(not blank(v) for v in x) for x in rows[:50]) > 1):
            continue
        if any(load.CIN.match(c.upper()) or MAIL.match(c) for c in cells):   # already data
            break
        s = sum(3 for c in cells if bare(c) in WORDS) + sum(.2 for c in cells if load.num(c) is None)
        if s > score:
            best, score = i, s
    return best


# ---------- reading one value: (value, problem). Both together mean that only part of it could be used ----------
class Reader:
    def __init__(self, known, clean):
        self.known, self.clean = known, clean
        self.districts = {plain(d): d for d in known["districts"]}
        self.sectors = {plain(s): s for s in known["sectors"]}
        self.statuses = {plain(s): s for s in known["statuses"]}
        self.types = {plain(s): s for s in known["types"]}

    def district(self, v):
        s = re.sub(r" (district|dist|dt)$", "", plain(as_text(v)))
        hit = self.districts.get(s) or SPELLINGS.get(s)
        if not hit and s not in NOT_OURS:
            near = difflib.get_close_matches(s, self.districts, 1, .88)
            hit = near and self.districts[near[0]]
        return (hit, None) if hit else (None, "not a Tamil Nadu district we know")

    def money(self, v, unit):
        if isinstance(v, str):
            if OTHER_MONEY.search(v):
                return None, "not in rupees"
            own = unit_of(v)
            if own:
                n = load.num(re.sub(r"(?i)\b(?:" + "|".join(w for _, w in UNIT_WORDS) + r")\b\.?|(?<=\d)(?:" + "|".join(w for _, w in UNIT_WORDS) + r")\b\.?", "", v))
                return (None, "not a number") if n is None else (n * own, None)
        n = load.num(v)
        return (None, "not a number") if n is None else (n * unit, None) if unit else (None, "unit")

    def finyear(self, v):
        d = load.date(v) if not isinstance(v, (int, float)) or v > 20000 else None
        if d and (d.day == 1 or MONTH_ONLY.match(as_text(v))):   # “Mar 2026” means the end of that month
            d = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)
        if not d:
            y = fin_year(as_text(v))
            d = y and dt.date(y, 3, 31)
        if not d or d.year < 1980:
            return None, "not a year we can read"
        return (d.isoformat(), None) if d <= dt.date.today() else (None, "that year hasn't ended yet")

    def started(self, v):
        s = as_text(v)
        d = dt.date(int(s), 1, 1) if re.fullmatch(r"1[89]\d\d|20\d\d", s) else load.date(v)
        return (d.isoformat(), None) if d and 1800 <= d.year and d <= dt.date.today() else (None, "not a date we can read")

    def one(self, kind, v, unit=None, col=None):
        s = as_text(v)
        if kind in ("money", "district", "finyear", "started"):
            return self.money(v, unit) if kind == "money" else getattr(self, kind)(v)
        if kind in ("name", "text"):
            return s[:500], None
        if kind == "cin":
            s = re.sub(r"\s", "", s).upper()
            return (s, None) if load.CIN.match(s) or load.FOREIGN.match(s) else (None, f"has {len(s)} characters, a CIN has 21" if len(s) != 21 and s[:1] in "LU" and s[1:3].isdigit() else "not a valid CIN")
        if kind == "email":
            good = [x for x in re.split(r"[,;/\s]+", s) if MAIL.match(x)]
            if not good:
                return None, "not an email address"
            return ", ".join(dict.fromkeys(good)).lower(), None if len(good) == len([x for x in re.split(r"[,;/\s]+", s) if x]) else "only part of it is an email address, and that part is used"
        if kind == "website":
            return (s, None) if "." in s and "@" not in s and " " not in s else (None, "not a web address")
        if kind == "pin":
            s = s.replace(" ", "")
            return (s, None) if re.fullmatch(r"[1-9]\d{5}", s) else (None, "a PIN code has 6 digits")
        if kind == "number":
            n = load.num(v)
            return (n, None) if n is not None and n >= 0 else (None, "not a number")
        if kind == "sectors":
            got = [self.sectors.get(plain(x)) for x in re.split(r"[,;|]", s) if x.strip()]
            if not any(got):
                return None, "not one of the app's sectors"
            return list(dict.fromkeys(filter(None, got))), None if all(got) else "some aren't the app's sectors, and those are left out"
        if kind == "status":
            hit = self.statuses.get(plain(s)) or STATUSES.get(plain(s))
            return (hit, None) if hit else (None, "not a status we know")
        if kind == "entity_type":
            hit = self.types.get(plain(s)) or TYPES.get(plain(s))
            return (hit, None) if hit else (None, "not a company type we know")
        # a team column follows its own rules
        if col["type"] == "yesno":
            s = {"y": "Yes", "yes": "Yes", "true": "Yes", "n": "No", "no": "No", "false": "No"}.get(s.lower(), s)
        elif col["type"] == "dropdown":
            s = next((o for o in col["options"] if o.lower() == s.lower()), s)
        elif col["type"] == "date":
            d = load.date(v)
            s = d.isoformat() if d else s
        elif col["type"] == "number":
            n = load.num(v)
            s = s if n is None else n
        try:
            return self.clean("custom." + col["key"], s, col), None
        except HTTPException as e:
            return None, str(e.detail)[0].lower() + str(e.detail)[1:]


# ---------- guessing where each column goes ----------
def share(values, good):
    return sum(map(bool, map(good, values))) / len(values) if values else 0


def guess(cols, reader, team):
    """A suggestion for each column, with how sure it is. Two columns never get the same place."""
    asks = []
    for c in cols:
        values, h = c["values"][:500], bare(c["head"])
        if not values:
            continue
        mine = next((t for t in team if plain(t["label"]) == plain(c["head"])), None)
        field, sure = WORDS.get(h) or (None, False)
        if mine and not (field and sure):
            field, sure = "custom." + mine["key"], True
        elif not field and h:
            near = difflib.get_close_matches(h, WORDS, 1, .87)
            field = WORDS[near[0]][0] if near else None
        # what the cells hold counts for more than what the column is called
        if share(values, lambda v: load.CIN.match(re.sub(r"\s", "", as_text(v)).upper())) >= .6:
            field, sure = "cin", True
        elif share(values, lambda v: MAIL.match(re.split(r"[,;/\s]+", as_text(v))[0])) >= .6 and field != "emails":
            field, sure = "emails", False
        elif field in ("district", "city") and not sure:
            field = "district" if share(values, lambda v: reader.district(v)[0]) >= .6 else "city"
        elif field and not field.startswith("custom."):
            kind = FIELDS[field][1]
            fits = share(values, (lambda v: load.num(v) is None) if kind in ("name", "text") else lambda v: reader.one(kind, v, 1)[0] not in (None, []))
            if fits < .3:
                field = None if not sure or kind not in ("name", "text") else field
            sure = sure and fits >= .6
        if field:
            # the newest year first, then the surer one, then the fuller one
            asks.append((field, sure, c["year"] or 0, len(c["values"]), -c["i"], c))
    taken = {}
    for field, sure, *_, c in sorted(asks, key=lambda a: (a[0], a[1], a[2], a[3], a[4]), reverse=True):
        if field in taken:
            c["note"] = f"“{taken[field]['head']}” already goes to {label_of(field, team)}"
        else:
            taken[field] = c
            c["field"], c["sure"] = field, sure


def label_of(field, team):
    return FIELDS[field][0] if field in FIELDS else next((t["label"] for t in team if "custom." + t["key"] == field), field)


# ---------- the two steps ----------
def known_values():
    with looking() as c:
        return c.execute("""select array(select distinct district from cbci.company where district<>'') districts, array(select distinct s from cbci.company, unnest(sectors) s) sectors,
            array(select distinct status from cbci.company where status<>'') statuses, array(select distinct entity_type from cbci.company where entity_type<>'') types,
            (select coalesce(json_agg(json_build_object('key',key,'label',label,'type',type,'options',options) order by id),'[]') from cbci.custom_column where not deleted) team""").fetchone()


def start(blob, filename, who, known_kind, clean):
    """Open a file and suggest a match for every column."""
    if not blob:
        fail("That file is empty")
    if known_kind:
        fail(f"This is the {known_kind} file. Use “Choose a file” in the first box: it needs no matching.")
    known = known_values()
    item = {"blob": bytes(blob), "filename": filename[:200], "token": secrets.token_urlsafe(16), "hash": hashlib.sha256(blob).hexdigest(), "at": time.time(), "known": known, "reader": Reader(known, clean)}
    out = look(item)
    with _lock:
        for k in [k for k, v in pending.items() if time.time() - v["at"] > KEEP_FOR]:
            del pending[k]
        pending[who] = item
    return out


def mine(token, who):
    item = pending.get(who)
    if not item or item["token"] != token:
        fail("This file is no longer open here. Choose it again.", 410)
    item["at"] = time.time()
    return item


def look(item, sheet=None, heading=None):
    if sheet is not None or "rows" not in item:
        item["sheets"], item["sheet"], item["rows"] = grid(item["blob"], sheet)
        heading = heading if heading is not None else heading_row(item["rows"])
    rows = item["rows"]
    if not rows:
        fail(f"The sheet “{item['sheet']}” is empty" if len(item["sheets"]) > 1 else "That file has no rows")
    heading = max(0, min(int(heading), 15, len(rows)))
    head, body = rows[heading - 1] if heading else (), rows[heading:]
    width = max(map(len, rows))
    cols = []
    for i in range(width):
        values = [r[i] for r in body if i < len(r) and not blank(r[i])]
        h = as_text(head[i]) if i < len(head) else ""
        if h or values:
            cols.append({"i": i, "head": h or f"Column {openpyxl.utils.get_column_letter(i + 1)}", "values": values, "year": fin_year(h) if h else None,
                         "field": "", "sure": False, "note": "", "unit": unit_of(h)})
    left_out, cols = cols[MAX_COLUMNS:], cols[:MAX_COLUMNS]
    if not any(c["values"] for c in cols):
        fail("There are headings but no rows under them")
    team = item["known"]["team"]
    guess(cols, item["reader"], team)
    item["heading"], item["cols"] = heading, {c["i"]: c for c in cols}
    last = as_last_time(item, cols, team)
    years = {c["year"] for c in cols if c["field"] in YEARLY}
    year = years.pop() if len(years) == 1 else None
    return {"token": item["token"], "filename": item["filename"], "sheets": item["sheets"], "sheet": item["sheet"], "heading": heading,
            "tops": [" | ".join(as_text(v) for v in r if not blank(v))[:90] for r in rows[:15]],
            "rows": sum(any(not blank(v) for v in r) for r in body), "left_out": [c["head"] for c in left_out], "last": last,
            "year": f"{year}-03-31" if year and dt.date(year, 3, 31) <= dt.date.today() else "",
            "fields": [{"key": k, "label": l, "money": kind == "money"} for k, (l, kind) in FIELDS.items()] + [{"key": "custom." + t["key"], "label": t["label"], "team": True} for t in team],
            "units": [{"size": k, "label": v} for k, v in UNITS.items()],
            "columns": [{"i": c["i"], "head": c["head"], "examples": list(dict.fromkeys(as_text(v)[:60] for v in c["values"][:40]))[:3], "filled": len(c["values"]),
                         "field": c["field"], "sure": c["sure"], "note": c["note"], "unit": c["unit"],
                         # cells that say “12 Cr” need no unit chosen
                         "plain": any(not (isinstance(v, str) and unit_of(v)) and load.num(v) is not None for v in c["values"])} for c in cols]}


def as_last_time(item, cols, team):
    """A list with the same columns was saved before: start with the same matches. Units written in a column name still come first."""
    from .saving import heads
    with looking() as c:
        r = c.execute("select match, who, at from cbci.import_match where heads=%s", (heads(item),)).fetchone()
    if not r or len({plain(c["head"]) for c in cols}) != len(cols):
        return None
    ours = {*FIELDS, *("custom." + t["key"] for t in team)}
    for c in cols:
        field, unit = r["match"].get(plain(c["head"]), ["", None])
        c["field"], c["sure"], c["note"] = field if field in ours and c["values"] else "", False, ""
        c["unit"] = c["unit"] or (unit if unit in UNITS else None)
    return {"who": r["who"], "at": r["at"].isoformat()}


def read(item, match, year=""):
    """Read every row the way the columns are matched now. Says what stops it, what can't be read, and what was understood differently."""
    reader, team, cols = item["reader"], item["known"]["team"], item["cols"]
    use, needs = [], []
    for m in match if isinstance(match, list) else []:
        field = m.get("field") if isinstance(m, dict) else None
        if not field:
            continue
        c = cols.get(m.get("i")) or fail("That column is not in the file")
        col = next((t for t in team if "custom." + t["key"] == field), None)
        if field not in FIELDS and not col:
            fail("That is not one of our columns")
        unit = m.get("unit") if m.get("unit") in UNITS else None
        use.append((c, field, FIELDS[field][1] if field in FIELDS else "team", unit, col))
    for f, n in Counter(f for _, f, *_ in use).items():
        if n > 1:
            needs.append(f"{n} columns go to {label_of(f, team)}. Keep one.")
    if not {"name", "cin"} & {f for _, f, *_ in use}:
        needs.append("Choose the column that holds the company name or the CIN.")
    for c, f, kind, unit, _ in use:
        if kind == "money" and not unit and any(load.num(v) is not None and not (isinstance(v, str) and unit_of(v)) for v in c["values"]):
            needs.append(f"Choose the unit for “{c['head']}”.")
    item["read"] = None
    if needs:
        return {"needs": needs}
    order = [*FIELDS, *("custom." + t["key"] for t in team)]
    use.sort(key=lambda u: order.index(u[1]))
    if year:
        year, wrong = reader.finyear(year)
        if wrong:
            fail("Year of figures: " + wrong)
    out, unusable, seen, half = [], [], {}, {}
    bad, as_, got = {}, {}, {}
    for number, r in enumerate(item["rows"][item["heading"]:], item["heading"] + 1):
        if all(blank(v) for v in r):
            continue
        rec = {}
        for c, f, kind, unit, col in use:
            v = r[c["i"]] if c["i"] < len(r) else None
            if blank(v):
                continue
            value, wrong = reader.one(kind, v, unit, col)
            if value is not None and f in ("revenue", "cap") and value < 0:
                value, wrong = None, "below zero"
            if wrong:
                bad.setdefault((c["head"], f, wrong), []).append((number, as_text(v)[:40]))
            if value is None:
                continue
            if kind in ("district", "status", "entity_type") and plain(v) != plain(value):
                as_.setdefault((c["head"], value), Counter())[as_text(v)] += 1
            if kind == "money":
                got.setdefault(c["i"], []).append(value)
            rec[f] = value
        name = rec.get("name", "")
        why = ("no company name or valid CIN" if not name and not rec.get("cin") else "a total, not a company" if re.fullmatch(r"(?i)(grand |sub ?-?)?totals?:?", name) and not rec.get("cin") else None)
        if why:
            unusable.append({"row": number, "why": why})
            if not name:
                half[number] = rec     # the Playground keeps these; a total is left out there too
            continue
        if year and any(k in rec for k in YEARLY) and not rec.get("fin_date"):
            rec["fin_date"] = year
        for key in filter(None, (rec.get("cin"), name and load.norm(name))):
            seen.setdefault(key, []).append(number)
        out.append({"row": number, **rec})
    twice, told = [], set()
    for rows in seen.values():
        if len(rows) > 1 and tuple(rows) not in told:
            told.add(tuple(rows))
            first = next(x for x in out if x["row"] == rows[0])
            twice.append({"name": first.get("name") or first["cin"], "rows": rows})
    item["read"], item["unusable"], item["half"], item["uses"] = out, unusable, half, {c["i"]: f for c, f, *_ in use}
    item["matched"] = {plain(c["head"]): [next((f for x, f, *_ in use if x is c), ""), next((u for x, _, _, u, _ in use if x is c), None)] for c in cols.values()}
    shown = [f for f in order if any(f in x for x in out)]
    cut = lambda xs, n=30: xs[:n]
    return {"needs": [], "ready": len(out), "fields": [{"key": f, "label": label_of(f, team), "money": f in FIELDS and FIELDS[f][1] == "money"} for f in shown],
            "preview": out[:10], "medians": {i: statistics.median(v) for i, v in got.items()},
            "read_as": [{"head": h, "to": to, "from": [f"{k} ({n})" if n > 1 else k for k, n in seen_.most_common(5)], "count": sum(seen_.values())} for (h, to), seen_ in as_.items()],
            "problems": [{"head": h, "label": label_of(f, team), "why": w, "count": len(x), "cells": [{"row": n, "text": t} for n, t in cut(x)]} for (h, f, w), x in sorted(bad.items(), key=lambda b: -len(b[1]))],
            "unusable": {"count": len(unusable), "rows": cut(unusable)}, "twice": {"count": len(twice), "rows": cut(twice)}}


def drop(token, who):
    with _lock:
        if pending.get(who, {}).get("token") == token:
            del pending[who]
