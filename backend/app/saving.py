"""Import any list, last part: show what would change, save it in one go, and make it possible to undo.
The rules: a blank never erases, what the team typed stays, older figures never replace newer ones, and one year's figures move together."""
import hashlib, json, re

import psycopg
from fastapi import HTTPException
from psycopg.types.json import Jsonb

import load
from . import imports, matching, upload
from .db import next_version, read as looking, tx

FIG = ("revenue", "profit", "ebitda")
SHOWN = 200   # rows listed under each heading
FIELDS = [f for f in imports.FIELDS if f not in ("name", "cin")]
COLUMNS = ["cin", "name", "inc", "listed", "source", "custom", *(f for f in FIELDS if f != "inc")]
fy = lambda d: "an unknown year" if not d else "FY" + d[2:4] if d[5:] == "03-31" else d
SAY = {"revenue": "revenue", "profit": "net profit", "ebitda": "EBITDA"}


def empty(v):
    return v is None or v == "" or v == []


def mails(v):
    return [x for x in re.split(r"[,;\s]+", str(v or "").lower()) if x]


def same(f, ours, theirs):
    """Whether two values say the same thing. A list's “12.4 Cr” is the same as our exact ₹12,40,12,345."""
    if empty(ours) or empty(theirs):
        return empty(ours) and empty(theirs)
    if f in (*FIG, "cap") and isinstance(ours, (int, float)) and isinstance(theirs, (int, float)):
        return abs(ours - theirs) <= .005 * max(abs(ours), abs(theirs))
    if f == "inc":   # a list often has only the year
        return ours == theirs or (theirs.endswith("-01-01") and ours[:4] == theirs[:4])
    if f == "emails":
        return set(mails(theirs)) <= set(mails(ours))
    if f == "website":
        bare = lambda s: re.sub(r"^(https?://)?(www\.)?|/+$", "", str(s).lower().strip())
        return bare(ours) == bare(theirs)
    if isinstance(ours, list) or isinstance(theirs, list):
        return set(ours) == set(theirs)
    return ours == theirs or (isinstance(ours, str) and isinstance(theirs, str) and imports.plain(ours) == imports.plain(theirs))


def figures(cur, rec):
    """Which of the list's figures may be used, or why not. A figure without its year, or from an older year, never replaces ours."""
    theirs, ours = [f for f in FIG if not empty(rec.get(f))], [f for f in FIG if not empty(cur[f])]
    if not theirs:
        return [], ""
    new, old = rec.get("fin_date"), cur["fin_date"]
    if not ours:
        return [*theirs, *(["fin_date"] if new else [])], ""
    if all(same(f, cur[f], rec[f]) for f in theirs) and (new == old or not new):
        return [], ""
    if not new:
        return [], "The list doesn't say which year these are for"
    if old and new < old:
        return [], f"Ours are newer: {fy(old)}, the list has {fy(new)}"
    if new == old:
        return theirs, ""
    missing = [f for f in ours if f not in theirs]
    if missing:   # taking a part would leave the rest blank or mix two years
        return [], f"The list has {fy(new)} but no {' or '.join(SAY[f] for f in missing)}, so our {fy(old)} set stays together"
    return [*theirs, "fin_date"], ""


def from_cin(cin):
    """What a CIN itself says: the year the company started and its type."""
    if len(cin) != 21:
        return {"entity_type": "Limited Liability Partnership"} if "-" in cin else {}
    kind = {"PTC": "Private Limited Company", "FTC": "Private Limited Company", "OPC": "Private Limited Company", "PLC": "Public Limited Company", "NPL": "Non-Profit"}.get(cin[12:15])
    return {**({"inc": f"{cin[8:12]}-01-01"} if 1800 <= int(cin[8:12]) <= 2100 else {}), **({"entity_type": kind} if kind else {})}


def plan(c, item, mode, lock=False):
    """Everything the list would do. The same code runs for the preview and for the save."""
    groups = matching.settle(item)
    ids = [e["company"]["id"] for e in groups["have"]]
    now = {r["id"]: r["j"] for r in c.execute(f"select id, to_jsonb(k) j from cbci.company k where id = any(%s) order by id {'for update' if lock else ''}", (ids,))}
    p = {"rows": [], "insert": [], "filled": [], "changed": [], "clash": [], "kept": [], "out": []}
    for e in groups["have"]:
        cur, rec = now.get(e["company"]["id"]), e["rec"]
        if cur is None:
            raise HTTPException(409, f"{e['company']['name']} was removed from the app while this list was open. Close the file and choose it again.")
        nxt, custom = dict(cur), dict(cur["custom"])
        usable, why = figures(cur, rec)
        newer = bool(usable and cur["fin_date"] and rec.get("fin_date") and rec["fin_date"] > cur["fin_date"])
        from_ = {k: len(p[k]) for k in ("filled", "changed", "kept")}   # where this company's lines start
        for f in [*(f for f in rec if f.startswith("custom.")), *FIELDS]:
            if f not in rec and not (f == "fin_date" and f in usable):
                continue
            theirs, team = rec.get(f), f.startswith("custom.")
            ours = custom.get(f[7:]) if team else cur[f]
            line = {"id": cur["id"], "company": cur["name"], "field": f, "now": ours, "after": theirs}
            if empty(theirs) or same(f, ours, theirs):
                continue
            if f in (*FIG, "fin_date") and f not in usable:
                if why and f != "fin_date":
                    p["kept"].append({**line, "why": why})
                continue
            held = team and not empty(ours) or f in cur["overrides"]
            if held and mode == "fill":
                p["kept"].append({**line, "why": "Your team set this"})
            elif held:
                p["clash"].append(line)
            elif not empty(ours) and mode == "fill":
                p["kept"].append({**line, "why": f"The list has newer figures, {fy(rec['fin_date'])}" if newer and f in (*FIG, "fin_date") else "We have a different value"})
            else:
                if f == "emails" and not empty(ours):   # another address is added, ours isn't lost
                    line["after"] = theirs = ", ".join(dict.fromkeys([*mails(ours), *mails(theirs)]))
                p["filled" if empty(ours) else "changed"].append(line)
                if team:
                    custom[f[7:]] = theirs
                else:
                    nxt[f] = theirs
        # figures of a new year are taken together or not at all
        part = lambda k: [x for x in p[k][from_[k]:] if x["field"] in (*FIG, "fin_date")]
        mine = part("filled") + part("changed")
        if usable and rec.get("fin_date") != cur["fin_date"] and part("kept"):
            for x in mine:
                p["filled" if empty(x["now"]) else "changed"].remove(x)
                nxt[x["field"]] = cur[x["field"]]
                p["kept"].append({**x, "why": "The figures of one year stay together"})
        nxt["custom"] = custom
        if nxt != cur:
            p["rows"].append(nxt)
    for e in groups["new"]:
        rec = e["rec"]
        if not rec.get("name"):
            p["out"].append({"row": rec["row"], "name": rec["cin"], "why": "New, but the list has no name for it"})
            continue
        cin = rec["cin"]
        p["insert"].append({"custom": {f[7:]: v for f, v in rec.items() if f.startswith("custom.")}, "sectors": [], **from_cin(cin), "status": "Not known",
                            **{f: rec[f] for f in FIELDS if not empty(rec.get(f))}, "cin": cin, "name": rec["name"], "source": "list", "listed": "Yes" if cin[0] == "L" and "-" not in cin else "No"})
    taken = c.execute("select name from cbci.company where cin = any(%s) limit 1", ([r["cin"] for r in p["insert"]],)).fetchone() if p["insert"] else None
    if taken:
        raise HTTPException(409, f"{taken['name']} was added to the app while this list was open. Close the file and choose it again.")
    for g, why in (("unsure", None), ("twice", "Listed more than once with different values, and no row was picked"), ("nocin", "Not found in the app, and it has no CIN"), ("outside", "Registered in another state"), ("skipped", "Left out by you")):
        for e in groups[g]:
            for rec in e["rows"] if g == "twice" else [e["rec"]] if g in ("unsure", "outside", "skipped") else [{"row": n, "name": e["rec"].get("name")} for n in e["rows"]]:
                p["out"].append({"row": rec["row"], "name": rec.get("name") or rec.get("cin"), "why": why or f"Not settled: {e['why'][0].lower() + e['why'][1:]}"})
    p["out"] += [{"row": x["row"], "name": "", "why": x["why"][0].upper() + x["why"][1:]} for x in item.get("unusable", [])]
    p["out"].sort(key=lambda x: x["row"])
    p["mark"] = hashlib.sha256(json.dumps([mode, p["rows"], p["insert"], p["clash"]], sort_keys=True, default=str).encode()).hexdigest()
    return p


def ready(item):
    if item.get("read") is None or item.get("found") is None:
        raise HTTPException(400, "Match the columns and find the companies first")
    matching.prepare(item)


def preview(item, mode):
    ready(item)
    mode = mode if mode in ("fill", "replace") else "fill"
    with looking() as c:
        p = plan(c, item, mode)
        seen = c.execute("select who, at from cbci.upload where file_hash=%s and undone_at is null order by id desc limit 1", (item["hash"],)).fetchone()
    # a value ten times bigger or smaller usually means the wrong unit
    jumps = [x for x in p["changed"] + p["clash"] + p["kept"] if isinstance(x["now"], (int, float)) and isinstance(x["after"], (int, float)) and x["now"] and x["after"] and not .1 < x["after"] / x["now"] < 10]
    known = [x for x in p["changed"] + p["clash"] + p["kept"] if x["field"] in (*FIG, "cap")]
    return {"mode": mode, "mark": p["mark"], "updated": len(p["rows"]), "added": len(p["insert"]),
            "counts": {k: len(p[k]) for k in ("filled", "changed", "insert", "clash", "kept", "out")},
            "lists": {k: p[k][:SHOWN] for k in ("filled", "changed", "clash", "kept", "out")} | {"insert": [{k: r.get(k) for k in ("name", "cin", "district", "revenue")} for r in p["insert"][:SHOWN]]},
            "jumps": {"count": len(jumps), "of": len(known), "first": jumps[0]} if len(jumps) else None,
            "seen": seen and {"who": seen["who"], "at": seen["at"].isoformat()}}


def heads(item):
    """What makes two files the same kind of list: the same column names, in any order."""
    return hashlib.sha256("|".join(sorted(imports.plain(c["head"]) for c in item["cols"].values())).encode()).hexdigest()


def save(item, mode, mark, who):
    ready(item)
    if not upload.busy.acquire(blocking=False):
        raise HTTPException(409, "Another file is being checked or loaded. Try again in a minute.")
    try:
        with tx() as c:
            c.execute("set local lock_timeout = '30s'")
            v = next_version(c)   # holds back other changes until this is done
            p = plan(c, item, mode, lock=True)
            if p["mark"] != mark:
                raise HTTPException(409, "Something in the app changed while you were looking. Check the changes again, then save.")
            if not (p["rows"] or p["insert"] or p["clash"]):
                raise HTTPException(400, "There is nothing to save")
            n = lambda: c.execute("select count(*) n from cbci.company").fetchone()["n"]
            before, ids = n(), [r["id"] for r in p["rows"]]
            c.execute("create temp table snap_list on commit drop as select * from cbci.company where id = any(%s)", (ids,))
            if ids:
                sets = ", ".join(f'"{f}"=r."{f}"' for f in ("custom", *FIELDS))
                c.execute(f"update cbci.company k set {sets}, version=%s, updated_at=now() from jsonb_populate_recordset(null::cbci.company, %s) r where k.id=r.id", (v, Jsonb(p["rows"])))
            new = []
            if p["insert"]:
                cols = ", ".join(f'"{f}"' for f in COLUMNS)
                new = [r["id"] for r in c.execute(f"""insert into cbci.company({cols}, version) select {cols}, %s
                                                      from jsonb_populate_recordset(null::cbci.company, %s) returning id""", (v, Jsonb(p["insert"])))]
            # what the team typed stays; the list's value waits under Differences
            old = []
            if p["clash"]:
                asked = [{"company_id": x["id"], "field": x["field"], "team_value": x["now"], "file_value": x["after"]} for x in p["clash"]]
                old = [r["j"] for r in c.execute("""select to_jsonb(x) j from cbci.conflict x join jsonb_to_recordset(%s) r(company_id int, field text) using (company_id, field)""", (Jsonb(asked),))]
                c.execute("""insert into cbci.conflict(company_id,field,team_value,file_value) select company_id,field,x->'team_value',x->'file_value'
                             from jsonb_array_elements(%s) x, jsonb_to_record(x) r(company_id int, field text)
                             on conflict(company_id,field) do update set team_value=excluded.team_value, file_value=excluded.file_value, at=now()""", (Jsonb(asked),))
            say = [f"{len(p['filled']):,} {'value' if len(p['filled']) == 1 else 'values'} filled in" if p["filled"] else "", f"{len(p['changed']):,} changed" if p["changed"] else "",
                   f"{len(new):,} {'company' if len(new) == 1 else 'companies'} added" if new else "", f"{len(p['clash']):,} to review under Differences" if p["clash"] else ""]
            summary = {"counts": [{"what": "Companies", "before": before, "after": n()}], "said": ", ".join(s for s in say if s)}
            # only the latest upload can be undone
            c.execute("delete from cbci.undo_row")
            c.execute("update cbci.upload set replaced=null where replaced is not null")
            # the data set stays the same one, so open screens fetch only these rows
            uid = c.execute("""insert into cbci.upload(who,kind,filename,summary,file_hash,dataset_id,replaced)
                               values(%s,'list',%s,%s,%s,(select value #>> '{}' from cbci.setting where key='dataset_id'),%s) returning id""",
                            (who, item["filename"], Jsonb(summary), item["hash"], Jsonb({"clash": [[x["id"], x["field"]] for x in p["clash"]], "old": old}))).fetchone()["id"]
            c.execute("""insert into cbci.undo_row(upload_id,tbl,row_id,before,after)
                         select %s,'company',k.id, case when s.id is null then null else to_jsonb(s) end, to_jsonb(k)
                         from cbci.company k left join snap_list s on s.id=k.id where k.id = any(%s)""", (uid, ids + new))
            if item.get("play"):   # the list in the Playground now knows the companies it added
                c.execute("""update cbci.play_row r set state='have', company_id=k.id from cbci.company k
                             where r.list_id=%s and r.company_id is null and r.state='none' and k.id = any(%s) and r.rec->>'cin' = k.cin""", (item["play"], new))
            else:
                c.execute("insert into cbci.import_match(heads,match,who) values(%s,%s,%s) on conflict(heads) do update set match=excluded.match, who=excluded.who, at=now()",
                          (heads(item), Jsonb(item["matched"]), who))
        return summary
    except psycopg.errors.LockNotAvailable:
        raise HTTPException(409, "Someone else is saving a change. Try again in a moment.")
    finally:
        upload.busy.release()


def undo_clashes(c, kept):
    """Take back what a list put under Differences, unless an Admin has settled it since."""
    still = {(r["company_id"], r["field"]) for r in c.execute("""delete from cbci.conflict x using jsonb_array_elements(%s) k
                  where x.company_id = (k->>0)::int and x.field = k->>1 returning x.company_id, x.field""", (Jsonb(kept.get("clash", [])),))}
    old = [o for o in kept.get("old", []) if (o["company_id"], o["field"]) in still]
    if old:
        c.execute("""insert into cbci.conflict select x.* from jsonb_populate_recordset(null::cbci.conflict, %s) x join cbci.company k on k.id=x.company_id
                     on conflict do nothing""", (Jsonb(old),))


def left_out(item, mode):
    """The rows that won't be saved, as they are in the file, with the reason."""
    ready(item)
    with looking() as c:
        out = plan(c, item, mode)["out"]
    cols, first = sorted(item["cols"]), item["heading"]
    rows = []
    for x in out:
        r = item["rows"][x["row"] - 1]
        rows.append([x["row"], x["why"], *(r[i].replace(tzinfo=None) if hasattr(r[i], "tzinfo") else r[i] for i in cols if i < len(r))])
    return ["Row", "Why it was not saved", *(item["cols"][i]["head"] for i in cols)], rows
