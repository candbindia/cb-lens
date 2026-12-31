"""Reads the harder questions with an AI service (Groq). It is sent the question and the names of the filters, never a company.
What comes back is only a filled-in form: the app checks it, sets the filters and does the searching itself.
Without a key this is off, and the app reads what it can by its own rules."""
import datetime as dt, json, os, re, threading, time
import httpx
from .db import read, tx

KEY = os.environ.get("GROQ_API_KEY", "").strip()
MODEL = os.environ.get("AI_MODEL", "").strip() or "openai/gpt-oss-120b"
URL = os.environ.get("AI_URL", "").strip() or "https://api.groq.com/openai/v1/chat/completions"
try:
    EACH = max(0, int(os.environ.get("AI_PER_PERSON", "") or 30))   # questions a day for one person
except ValueError:
    EACH = 30
ON = bool(KEY)
LONGEST = 300

DISTRICTS = """Ariyalur, Chengalpattu, Chennai, Coimbatore, Cuddalore, Dharmapuri, Dindigul, Erode, Kallakurichi, Kanchipuram, Kanyakumari, Karur, Krishnagiri, Madurai, Mayiladuthurai, Nagapattinam, Namakkal, Nilgiris, Perambalur, Pudukkottai, Ramanathapuram, Ranipet, Salem, Sivaganga, Tenkasi, Thanjavur, Theni, Thiruvallur, Thiruvarur, Thoothukudi, Tiruchirappalli, Tirunelveli, Tirupattur, Tiruppur, Tiruvannamalai, Vellore, Viluppuram, Virudhunagar"""
KINDS = """textile, spinning, garment, food, rice, dairy, poultry, agriculture, edible oil, sugar, sago, silk, tea, seafood, auto, electric vehicle, pump, valve, engineering, foundry, steel, chemical, plastic, rubber, solar, wind energy, hospital, pharma, medical equipment, school, college, software, hotel, jewellery, leather, construction, logistics, packaging, paper, printing, granite, cement, finance"""
AMOUNTS = ["revenue", "net_profit", "paid_up_capital", "authorised_capital", "equity_raised"]
CHOICES = {
    "profit_or_loss": ["any", "profit", "loss"],
    "status": ["any", "active", "struck off", "liquidation", "insolvency", "dormant", "amalgamated"],
    "company_type": ["any", "private limited", "public limited", "llp", "non-profit", "one person"],
    "ipo_size": ["any", "mainboard", "sme", "mainboard or sme"],
    "order": ["any", "largest revenue", "smallest revenue", "highest profit", "highest margin", "newest", "oldest"],
}
KIND = ["find companies", "explain or advise", "one named company", "something else"]
FIELDS = ["business", "places", *AMOUNTS, "started", *CHOICES, "team"]


def schema():
    number, year = {"type": ["number", "null"]}, {"type": ["integer", "null"]}
    thing = lambda props: {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}
    many = lambda x: {"type": "array", "items": x}
    return thing({
        "business": many({"type": "string"}), "places": many({"type": "string"}),
        **{f"{k}_{end}": number for k in AMOUNTS for end in ("min", "max")}, "started_from": year, "started_to": year,
        **{k: {"type": "string", "enum": v} for k, v in CHOICES.items()},
        "team": many(thing({"column": {"type": "string"}, "choice": {"type": "string"}})),
        "guesses": many(thing({"words": {"type": "string"}, "field": {"type": "string", "enum": FIELDS}})),
        "left_out": many({"type": "string"}),
        "kind": {"type": "string", "enum": KIND}})


def rules(columns):
    year = dt.date.today().year
    team = "; ".join(f"{c['label']}: {', '.join(c['options'][:12])}" for c in columns if c["type"] == "dropdown" and c["options"])[:900]
    return f"""You turn a question about companies in Tamil Nadu, India into filters for a list. You never answer it and never name companies. The year is {year}.
business: what the companies do, in plain lower-case words, one kind each. Use the word from this list only if it means the same: {KINDS}. Otherwise use the word in the question, such as "toy". Never swap it for a different or wider kind. For "suppliers to hospitals" give what they would make, such as "medical equipment", not "hospital".
places: districts, or a town if one is named. Districts: {DISTRICTS}. "near X" or "around X": X and its 2 or 3 closest districts. For a region, the districts in it: Kongu is Coimbatore, Tiruppur, Erode, Namakkal, Salem, Karur; the delta is Thanjavur, Thiruvarur, Nagapattinam, Mayiladuthurai; the hills are Nilgiris; the south is Madurai and below; the coast is the districts on the sea.
Amounts are in rupees crore (1 crore = 100 lakh). Use null when not asked for. Sizes with no number are revenue: small up to 50, mid-size 50 to 500, big or large from 500. A loss is a negative net_profit.
started_from, started_to: year of incorporation. New or young: started_from {year - 5}. Old or established: started_to {year - 25}. "10 years old or newer": started_from {year - 10}.
status, company_type, profit_or_loss, ipo_size, order: "any" unless asked for.
team: only from these columns and choices: {team or "none"}.
guesses: every phrase you had to interpret (such as "mid-size" or "near Salem"), copied exactly from the question, with the field you set for it.
left_out: every phrase that no filter above can do, copied exactly: growth, employees, owners, contacts, customers, loans, margins, products not covered, and anything said with "not" or "except". Never drop a phrase silently, and never set a filter that was not asked for.
kind: "find companies" for anything that a list of companies could answer, even a bare phrase ("food makers near Salem") or "who sells tea", and also when part of it is left out. "explain or advise": why something happened, where to invest, a comparison, a forecast. "one named company": about a single company. "something else": not about finding companies, such as the weather or writing an email."""


class Busy(Exception):
    """No answer this time. used: the free questions are gone for today."""
    def __init__(self, used=False):
        self.used = used


_web = httpx.Client(timeout=httpx.Timeout(15, connect=5), limits=httpx.Limits(keepalive_expiry=60))
_until, _used = 0.0, False   # the service said to wait until then
_known: dict = {}            # answers of the last day, so the same question is only paid for once
_lock = threading.Lock()


def number(v, whole=False):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or abs(v) > 1e7:
        return None
    return int(v) if whole else round(float(v), 4)


def words(v, most=8):
    return list(dict.fromkeys(re.sub(r"\s+", " ", str(x)).strip()[:60] for x in v if isinstance(x, str) and x.strip()))[:most] if isinstance(v, list) else []


def checked(x, columns):
    """Only what the form allows gets through, whatever the AI wrote."""
    if not isinstance(x, dict):
        raise Busy()
    out = {"is_list": x.get("kind") == KIND[0], "business": words(x.get("business"), 5), "places": words(x.get("places"), 12), "left_out": words(x.get("left_out"))}
    for k in AMOUNTS:
        lo, hi = number(x.get(k + "_min")), number(x.get(k + "_max"))
        out[k] = [hi, lo] if lo is not None and hi is not None and lo > hi else [lo, hi]
    a, b = (y if y and 1800 <= y <= dt.date.today().year else None for y in (number(x.get("started_from"), True), number(x.get("started_to"), True)))
    out["started"] = [b, a] if a and b and a > b else [a, b]
    for k, allowed in CHOICES.items():
        out[k] = x.get(k) if x.get(k) in allowed else "any"
    have = {(c["label"].lower(), str(o).lower()): (c["key"], o) for c in columns if c["type"] == "dropdown" for o in c["options"]}
    asked = [t for t in x.get("team") or [] if isinstance(t, dict)] if isinstance(x.get("team"), list) else []
    team = [have.get((str(t.get("column", "")).lower().strip(), str(t.get("choice", "")).lower().strip())) for t in asked]
    out["team"] = [{"key": t[0], "choice": t[1]} for t in dict.fromkeys(t for t in team if t)]
    guesses = [g for g in x.get("guesses") or [] if isinstance(g, dict)] if isinstance(x.get("guesses"), list) else []
    out["guesses"] = [{"words": str(g["words"]).strip()[:60], "field": g["field"]} for g in guesses[:8] if g.get("field") in FIELDS and str(g.get("words") or "").strip()]
    return out


def call(question, columns):
    """One question to the service."""
    global _until, _used
    if time.time() < _until:
        raise Busy(_used)
    body = {"model": MODEL, "temperature": 0, "max_completion_tokens": 1500,
            "messages": [{"role": "system", "content": rules(columns)}, {"role": "user", "content": question}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "filters", "strict": True, "schema": schema()}}}
    if "gpt-oss" in MODEL:
        body |= {"reasoning_effort": "low", "include_reasoning": False}
    try:
        r = _web.post(URL, json=body, headers={"Authorization": "Bearer " + KEY})
        if r.status_code == 400 and "schema" in r.text:   # now and then it fills the form in wrongly; asked again, it nearly always gets it right
            r = _web.post(URL, json=body, headers={"Authorization": "Bearer " + KEY})
    except httpx.HTTPError as e:
        print("AI: no answer,", type(e).__name__, flush=True)
        raise Busy()
    if r.status_code == 429:
        try:
            wait = float(r.headers.get("retry-after", 20))
        except ValueError:
            wait = 20
        # a short wait is the limit per minute; a long one means the day's questions are gone
        _until, _used = time.time() + min(max(wait, 1), 3600), wait > 180
        raise Busy(_used)
    if r.status_code != 200:
        # the reason goes to the server's log, for the Admin; it never holds the key
        print(f"AI: the service answered {r.status_code}:", r.text[:300].replace(KEY, "***") if KEY else "", flush=True)
        raise Busy()
    try:
        return checked(json.loads(r.json()["choices"][0]["message"]["content"]), columns)
    except (KeyError, IndexError, TypeError, ValueError):
        print("AI: the answer could not be read", flush=True)
        raise Busy()


TODAY = "(now() at time zone 'Asia/Kolkata')::date"


def ask(question, who):
    """state: ok with the filled-in form, off, busy (try again), used (free questions gone) or limit (this person's own share)."""
    question = re.sub(r"\s+", " ", question).strip()
    if not ON:
        return {"state": "off"}
    with read() as c:
        columns = c.execute("select key,label,type,options from cbci.custom_column where not deleted and type='dropdown' order by id").fetchall()
    same = (question.lower(), json.dumps(columns, default=str), dt.date.today())
    if same in _known:
        return {"state": "ok", "form": _known[same]}
    with tx() as c:
        c.execute(f"delete from cbci.ask_day where day < {TODAY} - 31")
        mine = c.execute(f"""insert into cbci.ask_day as a(day,who,n) select {TODAY},%s,1 where %s > 0
                             on conflict(day,who) do update set n=a.n+1 where a.n < %s returning n""", (who, EACH, EACH)).fetchone()
    if not mine:
        return {"state": "limit", "each": EACH}
    try:
        form = call(question, columns)
    except Busy as e:
        with tx() as c:   # a question that got no answer isn't counted
            c.execute(f"update cbci.ask_day set n=n-1 where day={TODAY} and who=%s and n>0", (who,))
        return {"state": "used" if e.used else "busy"}
    with _lock:
        if len(_known) >= 500:
            _known.clear()
        _known[same] = form
    return {"state": "ok", "form": form}
