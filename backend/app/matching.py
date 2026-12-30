"""Import any list, second part: which companies of the list do we already have?
A CIN decides. Without one, a name counts only when it is the same and nothing speaks against it. Anything less is for a person to decide."""
import difflib, re
from collections import defaultdict

from fastapi import HTTPException
from psycopg.rows import tuple_row

import load
from .db import read as looking

PAGE = 25
SHORT = {"ENGG": "ENGINEERING", "ENGR": "ENGINEER", "ENGRS": "ENGINEERS", "INDS": "INDUSTRIES", "INDUS": "INDUSTRIES", "MFG": "MANUFACTURING", "MFRS": "MANUFACTURERS", "CO": "COMPANY", "CORPN": "CORPORATION",
         "INTL": "INTERNATIONAL", "TECHS": "TECHNOLOGIES", "SREE": "SRI", "SHREE": "SRI", "SHRI": "SRI", "ENTP": "ENTERPRISES", "TEX": "TEXTILES", "PROD": "PRODUCTS", "SYS": "SYSTEMS", "BROS": "BROTHERS"}
DROP = {"PRIVATE", "PVT", "LIMITED", "LTD", "LLP", "OPC", "THE", "P", "L"}
GROUPS = ("unsure", "twice", "have", "new", "nocin", "outside", "skipped")
ALMOST = "Same name, apart from words like Private Limited"


def words(name):
    """The words that tell one company from another: no “Private Limited”, short forms written out, K.V.R. as KVR."""
    s = re.sub(r"^\s*M/S\.?\s*", "", str(name).upper())
    s = re.sub(r"[^A-Z0-9]+", " ", re.sub(r"\((P|OPC|PVT)\)|['’`]", " ", s).replace("(I)", " INDIA ").replace("&", " AND "))
    out, run = [], ""
    parts = s.split()
    while len(parts) > 1 and parts[-1] in DROP:   # only at the end, where they are the legal form
        parts.pop()
    for w in parts + [""]:
        if len(w) == 1:
            run += w
            continue
        if run:
            out.append(run)
            run = ""
        if w:
            out.append(SHORT.get(w, w))
    return out


class Book:
    """Every company we have, arranged so a name can be looked up fast."""
    def __init__(self):
        self.by_cin, self.by_name, self.by_core, self.by_word, self.near = {}, defaultdict(list), defaultdict(list), defaultdict(list), {}
        with looking() as c:
            self.rows = c.cursor(row_factory=tuple_row).execute("select id,cin,name,district,status,revenue from cbci.company").fetchall()
        self.at = {r[0]: i for i, r in enumerate(self.rows)}
        for i, r in enumerate(self.rows):
            w = words(r[2])
            self.by_cin[r[1]] = i
            self.by_name[load.norm(r[2])].append(i)
            self.by_core["".join(w)].append(i)
            for x in set(w):
                self.by_word[x].append(i)
        self.starts = defaultdict(list)
        for x in self.by_word:
            self.starts[x[:3]].append(x)

    def show(self, i):
        return dict(zip(("id", "cin", "name", "district", "status", "revenue"), self.rows[i]))

    def alike(self, name, district):
        """Up to five companies whose names are close, the closest first."""
        w = words(name)
        core, found = "".join(w), {}
        if not core:
            return []
        pools = []
        for x in set(w):
            if x in self.by_word:
                pools.append(self.by_word[x])
            elif len(x) > 4:   # a word nobody uses may be a typing slip
                if x not in self.near:
                    self.near[x] = difflib.get_close_matches(x, [y for y in self.starts[x[:3]] if abs(len(y) - len(x)) < 3], 3, .8)
                pools += [self.by_word[y] for y in self.near[x]]
        # the rare words say most: “Balaji” before “Industries”
        for pool in sorted(pools, key=len)[:5]:
            if len(pool) <= 2500 or not found:
                for i in pool[:5000]:
                    found[i] = found.get(i, 0) + 1 / len(pool)
        for i in self.by_core.get(core, []):
            found[i] = 9
        scored = []
        for i in sorted(found, key=found.get, reverse=True)[:30]:
            other = words(self.rows[i][2])
            s = difflib.SequenceMatcher(None, core, "".join(other), autojunk=False).ratio()
            if len(w) > 1 and set(w) <= set(other):   # “Shanthi Gears” in “Shanthi Gears Products”
                s = max(s, .85)
            if s >= .8:
                scored.append((s + (.05 if district and self.rows[i][3] == district else 0) + (.01 if self.rows[i][4] == "Active" else 0), i))
        return [i for _, i in sorted(scored, reverse=True)[:5]]


def first_look(rec, book):
    """What the file alone tells us about one row: the company it is, or who it might be and why that isn't sure."""
    cin, name, district = rec.get("cin"), rec.get("name", ""), rec.get("district")
    same = book.by_name.get(load.norm(name), []) if name else []
    if cin:
        i = book.by_cin.get(cin)
        if i is not None:
            a, b = "".join(words(name)), "".join(words(book.rows[i][2]))
            if name and difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() < .5 and a not in b and b not in a:
                return {"options": [i, *(x for x in same if x != i)][:5], "why": f"This CIN belongs to {book.rows[i][2]}"}
            return {"hit": i, "how": "Same CIN"}
        close = same or (book.by_core.get("".join(words(name)), []) if name else [])
        return {"options": close[:5], "why": "We have this name with another CIN"} if close else {}
    if len(same) == 1:
        there = book.rows[same[0]][3]
        if not district or not there or district == there:
            return {"hit": same[0], "how": "Same name"}
        return {"options": same, "why": f"Same name, but we have it in {there}"}
    if same:
        return {"options": same[:5], "why": f"{len(same)} companies have this name"}
    core = book.by_core.get("".join(words(name)), []) if words(name) else []
    if len(core) == 1:   # only the legal form or a short form is different
        there = book.rows[core[0]][3]
        if district and there:
            return {"hit": core[0], "how": "Same name and district"} if district == there else {"options": core, "why": f"Same name, but we have it in {there}"}
        return {"options": core, "why": ALMOST}
    near = book.alike(name, district)
    return {"options": near, "why": "Similar names"} if near else {}


def outside(cin):
    """A company registered in another state. TZ is Coimbatore's registrar."""
    return bool(cin) and len(cin) == 21 and cin[6:8] not in ("TN", "TZ")


def prepare(item):
    """Look every row up once. Choices are applied on top, so making one is quick."""
    if item.get("read") is None:
        raise HTTPException(400, "Match the columns first")
    mark = [(r["row"], r.get("name"), r.get("cin"), r.get("district")) for r in item["read"]]
    if item.get("mark") != mark:
        book = Book()
        item["found"] = {}
        for r in item["read"]:
            f = first_look(r, book)
            item["found"][r["row"]] = {"hit": book.show(f["hit"]) if "hit" in f else None, "how": f.get("how", ""), "why": f.get("why", ""), "options": [book.show(i) for i in f.get("options", [])]}
        item["mark"], item["choices"], item["use"] = mark, {}, {}


def settle(item):
    """Put every row in its group, after what the person chose."""
    groups, at = {g: [] for g in GROUPS}, defaultdict(list)
    for r in item["read"]:
        f, pick = item["found"][r["row"]], item["choices"].get(r["row"])
        e = {"rec": r, "how": f["how"], "chosen": pick is not None, "company": None}
        if pick == "skip":
            groups["skipped"].append(e)
            continue
        if isinstance(pick, dict) or (pick is None and f["hit"]):
            e["company"] = pick if isinstance(pick, dict) else f["hit"]
            e["how"] = "Chosen by you" if isinstance(pick, dict) else f["how"]
            at[("id", e["company"]["id"])].append(e)
        elif pick is None and f["options"]:
            groups["unsure"].append({**e, "why": f["why"], "options": f["options"]})
        elif outside(r.get("cin")):
            groups["outside"].append(e)
        else:
            at[("new", r.get("cin") or load.norm(r.get("name", "")))].append(e)
    for key, es in at.items():
        kind = "have" if key[0] == "id" else "new" if es[0]["rec"].get("cin") else "nocin"
        # rows for one company are put together; where they say different things, a person picks the row
        differ = sorted({k for a in es for b in es for k in a["rec"].keys() & b["rec"].keys() if k not in ("row", "name") and a["rec"][k] != b["rec"][k]}) if len(es) > 1 else []
        use = item["use"].get(str(key))
        if differ and use not in [e["rec"]["row"] for e in es]:
            groups["twice"].append({"key": str(key), "company": es[0]["company"], "rows": [e["rec"] for e in es], "differ": differ, "rec": es[0]["rec"]})
            continue
        es.sort(key=lambda e: e["rec"]["row"] != use)
        rec = {}
        for e in es:
            rec = {**e["rec"], **rec}
        groups[kind].append({**es[0], "rec": rec, "rows": sorted(e["rec"]["row"] for e in es), "key": str(key) if differ else None, "chosen": any(e["chosen"] for e in es)})
    return groups


def choose(item, choices, use):
    """Remember what the person decided. A company is checked against the database, not taken from the screen."""
    known = {r["row"] for r in item["read"]}
    ids = {v for v in choices.values() if type(v) is int and 0 < v < 2**31}
    with looking() as c:
        there = {r["id"]: r for r in c.execute("select id,cin,name,district,status,revenue from cbci.company where id = any(%s)", (list(ids),))} if ids else {}
    ready = {}
    for row, v in choices.items():
        if not str(row).isdigit() or int(row) not in known:
            raise HTTPException(400, "That row is not in the list")
        row = int(row)
        if v is not None and v not in ("new", "skip") and (type(v) is not int or v not in there):
            raise HTTPException(400, "That company is no longer in the app")
        if v == "new" and any(o["cin"] == next(r for r in item["read"] if r["row"] == row).get("cin") for o in item["found"][row]["options"]):
            raise HTTPException(400, "Another company already has this CIN, so it can't be added as new")
        ready[row] = there[v] if type(v) is int else v
    for row, v in ready.items():
        item["choices"].pop(row, None) if v is None else item["choices"].__setitem__(row, v)
    for key, row in use.items():
        item["use"].pop(key, None) if row is None else item["use"].__setitem__(key, row)


def find(item, body):
    prepare(item)
    choices, use = body.get("choices") or {}, body.get("use") or {}
    if not isinstance(choices, dict) or not isinstance(use, dict):
        raise HTTPException(400, "Nothing to change")
    if choices or use:
        choose(item, choices, use)
    groups = settle(item)
    if body.get("first") is True:   # take the company for every row whose name is the same but for its legal form
        singles = {e["rec"]["row"]: e["options"][0]["id"] for e in groups["unsure"] if e["why"] == ALMOST}
        choose(item, singles, {})
        groups = settle(item)
    open_ = body.get("group") if groups.get(body.get("group")) else next((g for g in GROUPS if groups[g]), "have")
    entries = groups[open_]
    start = max(0, min(int(body.get("start") or 0), (len(entries) - 1) // PAGE * PAGE if entries else 0))
    return {"counts": {g: len(groups[g]) for g in GROUPS}, "group": open_, "start": start, "page": PAGE, "entries": entries[start:start + PAGE],
            "almost": sum(e["why"] == ALMOST for e in groups["unsure"])}
