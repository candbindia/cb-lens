"""The Playground: a person's own copy of a list. Every column and row is kept, nobody else can open it, and it never changes the main data.
What the app knows about a company isn't copied here: only which company it is, so the screen always shows today's figures."""
import secrets, time

from fastapi import HTTPException
from psycopg.types.json import Jsonb

from . import data, imports, matching
from .db import read as looking, tx

MOST = 10          # lists per person
NOTE = 2000        # letters in a note


def fail(msg, code=400):
    raise HTTPException(code, msg)


def own(c, lid, who, lock=False):
    """The list, if it is this person's. To anyone else, Admins too, it doesn't exist."""
    return c.execute("select id, name, filename, at, columns from cbci.play_list where id=%s and owner=%s" + (" for update" if lock else ""), (lid, who)).fetchone() or fail("That list isn't in your Playground", 404)


def lists(who):
    with looking() as c:
        return c.execute("""select l.id, l.name, l.filename, l.at, count(r.*) rows, count(*) filter (where r.state='have' and r.company_id is not null) have,
                                   count(*) filter (where r.state='unsure') unsure, count(*) filter (where r.note<>'') notes
                            from cbci.play_list l left join cbci.play_row r on r.list_id=l.id where l.owner=%s group by l.id order by l.id desc""", (who,)).fetchall()


def keep(item, name, who):
    """Put a list that has been matched into the Playground."""
    if item.get("read") is None:
        fail("Match the columns first")
    name = " ".join(str(name or "").split())[:80] or fail("Give the list a name")
    matching.prepare(item)
    cols = [item["cols"][i] for i in sorted(item["cols"])]
    goes = {c["i"]: item["uses"].get(c["i"], "") for c in cols}
    kinds = {i: imports.FIELDS[f][1] if f in imports.FIELDS else "" for i, f in goes.items()}
    columns = [{"head": c["head"], "field": goes[c["i"]], "money": kinds[c["i"]] == "money"} for c in cols]
    recs, half = {r["row"]: r for r in item["read"]}, item["half"]
    out = []
    for n, raw in enumerate(item["rows"][item["heading"]:], item["heading"] + 1):
        rec, pick = recs.get(n, half.get(n)), item["choices"].get(n)
        if rec is None or pick == "skip":       # an empty row, a total, or one left out
            continue
        cells = []
        for c in cols:
            v, f = raw[c["i"]] if c["i"] < len(raw) else None, goes[c["i"]]
            # an amount in rupees when it could be read; anything else as it stands in the file
            cells.append(None if imports.blank(v) else rec[f] if f in rec and kinds[c["i"]] in ("money", "number") else imports.as_text(v)[:500])
        found, cid, why, options = item["found"].get(n, {}), None, "", []
        if n in half:
            state = "noname"
        elif isinstance(pick, dict) or (pick is None and found.get("hit")):
            state, cid = "have", (pick if isinstance(pick, dict) else found["hit"])["id"]
        elif pick is None and found.get("options"):
            state, why, options = "unsure", found["why"], [o["id"] for o in found["options"]]
        else:
            state = "none"
        out.append((n, Jsonb(cells), Jsonb({k: v for k, v in rec.items() if k != "row"}), state, cid, why, options))
    with tx() as c:
        c.execute("select pg_advisory_xact_lock(hashtext('play' || %s))", (who,))   # one at a time per person, so the limit holds
        if c.execute("select count(*) n from cbci.play_list where owner=%s", (who,)).fetchone()["n"] >= MOST:
            fail(f"You have {MOST} lists already. Delete one you've finished with, then try again.", 409)
        lid = c.execute("insert into cbci.play_list(owner,name,filename,columns) values(%s,%s,%s,%s) returning id", (who, name, item["filename"], Jsonb(columns))).fetchone()["id"]
        # a company may have been removed since the list was matched
        there = {r["id"] for r in c.execute("select id from cbci.company where id = any(%s)", ([r[4] for r in out if r[4]],))}
        with c.cursor().copy("copy cbci.play_row(list_id,row,cells,rec,state,company_id,why,options) from stdin") as cp:
            cp.set_types(["int4", "int4", "jsonb", "jsonb", "text", "int4", "text", "int4[]"])
            for n, cells, rec, state, cid, why, options in out:
                cp.write_row((lid, n, cells, rec, "none" if cid and cid not in there else state, cid if cid in there else None, why, options))
    return {"id": lid, "rows": len(out)}


def show(lid, who):
    with looking() as c:
        l = own(c, lid, who)
        rows = c.execute("""select row, cells, case when state='have' and company_id is null then 'none' else state end state, company_id company, why, options, note
                            from cbci.play_row where list_id=%s order by row""", (lid,)).fetchall()
    return {**l, "rows": rows}


def rename(lid, name, who):
    name = " ".join(str(name or "").split())[:80] or fail("Give the list a name")
    with tx() as c:
        own(c, lid, who, lock=True)
        c.execute("update cbci.play_list set name=%s where id=%s", (name, lid))
    return {"ok": True}


def delete(lid, who):
    with tx() as c:
        own(c, lid, who, lock=True)
        c.execute("delete from cbci.play_list where id=%s", (lid,))   # its rows and notes go with it
    return {"ok": True}


def change(lid, row, body, who):
    """A note, or which company a row is."""
    with tx() as c:
        own(c, lid, who)
        r = c.execute("select state from cbci.play_row where list_id=%s and row=%s for update", (lid, row)).fetchone() or fail("That row isn't in the list", 404)
        if "note" in body:
            note = body["note"]
            if not isinstance(note, str) or len(note) > NOTE:
                fail(f"A note can have up to {NOTE:,} letters")
            c.execute("update cbci.play_row set note=%s where list_id=%s and row=%s", (note.strip(), lid, row))
        if "company" in body:
            cid = body["company"]
            if cid is None:
                c.execute("update cbci.play_row set state=case when not jsonb_exists_any(rec, array['name','cin']) then 'noname' else 'none' end, company_id=null where list_id=%s and row=%s", (lid, row))
            elif type(cid) is not int or not 0 < cid < 2**31 or not c.execute("select 1 from cbci.company where id=%s", (cid,)).fetchone():
                fail("That company is no longer in the app")
            else:
                c.execute("update cbci.play_row set state='have', company_id=%s where list_id=%s and row=%s", (cid, lid, row))
        return c.execute("select row, state, company_id company, note from cbci.play_row where list_id=%s and row=%s", (lid, row)).fetchone()


FOUND = {"have": "In the app", "unsure": "Not sure", "none": "Not in the app", "noname": "No name"}


def table(lid, picked, who):
    """The chosen rows for an Excel file: the list's own columns, what the app has today, and the notes. Amounts are in ₹ Crores."""
    l = show(lid, who)
    if not isinstance(picked, list) or not all(type(n) is int for n in picked):
        fail("Nothing to export")
    at = {r["row"]: r for r in l["rows"]}
    rows = [at[n] for n in dict.fromkeys(picked) if n in at] or fail("Nothing to export")
    with looking() as c:
        ours = {r["id"]: r for r in data.rows_for(c, "where id = any(%s)", ([r["company"] for r in rows if r["company"]],))}
        years = {r["id"]: r["fin_date"] for r in c.execute("select id, fin_date from cbci.company where id = any(%s)", (list(ours),))}
    cr = lambda v: round(v / 1e7, 4) if isinstance(v, (int, float)) else v
    head = [c["head"] if not c["money"] or imports.unit_of(c["head"]) == 1e7 else f"{c['head']}, in ₹ Cr" for c in l["columns"]]
    head += ["Your note", "Found", "App: company", "App: CIN", "App: district", "App: revenue (₹ Cr)", "App: net profit (₹ Cr)", "App: EBITDA (₹ Cr)", "App: figures as on", "App: IPO screen"]
    out = []
    for r in rows:
        o = ours.get(r["company"])
        out.append([*(cr(v) if c["money"] else v for c, v in zip(l["columns"], r["cells"])), r["note"], FOUND[r["state"]],
                    *([o["name"], o["cin"], o["district"], cr(o["revenue"]), cr(o["profit"]), cr(o["ebitda"]), years.get(o["id"]), o["ipo"] or o["screen"]] if o else [None] * 8)])
    return head, out


def to_main(lid, who):
    """Open a private list for Check and save, as if it had just been matched. Only what is settled goes further."""
    with looking() as c:
        l = own(c, lid, who)
        rows = c.execute("select row, cells, rec, state, company_id, why, options from cbci.play_row where list_id=%s order by row", (lid,)).fetchall()
    known = imports.known_values()
    team = {"custom." + t["key"] for t in known["team"]}   # a team column may have been deleted since
    read, unusable, found, ask = [], [], {}, []
    for r in rows:
        if r["state"] == "noname" or (r["company_id"] is None and not (r["rec"].get("name") or r["rec"].get("cin"))):
            unusable.append({"row": r["row"], "why": "no company name or valid CIN"})
            continue
        rec = {"row": r["row"], **{k: v for k, v in r["rec"].items() if not k.startswith("custom.") or k in team}}
        read.append(rec)
        found[r["row"]] = {"hit": r["company_id"], "how": "From your Playground", "why": r["why"] if r["state"] == "unsure" else "", "options": r["options"] if r["state"] == "unsure" else []}
        if r["company_id"] is None and r["state"] != "unsure" and rec.get("cin"):
            ask.append(rec)
    ids = {i for f in found.values() for i in [f["hit"], *f["options"]] if i}
    with looking() as c:
        there = {x["id"]: x for x in c.execute("select id,cin,name,district,status,revenue from cbci.company where id = any(%s)", (list(ids),))}
        taken = {x["cin"] for x in c.execute("select cin from cbci.company where cin = any(%s)", ([r["cin"] for r in ask],))} if ask else set()
    for f in found.values():
        f["hit"], f["options"] = there.get(f["hit"]), [there[i] for i in f["options"] if i in there]
    if taken:   # someone added this CIN after the list was kept
        book = matching.Book()
        for r in ask:
            if r["cin"] in taken:
                x = matching.first_look(r, book)
                found[r["row"]] = {"hit": book.show(x["hit"]) if "hit" in x else None, "how": x.get("how", ""), "why": x.get("why", ""), "options": [book.show(i) for i in x.get("options", [])]}
    item = {"token": secrets.token_urlsafe(16), "at": time.time(), "filename": l["name"], "hash": f"playground:{lid}", "play": lid, "known": known,
            "read": read, "unusable": unusable, "found": found, "choices": {}, "use": {}, "mark": [(r["row"], r.get("name"), r.get("cin"), r.get("district")) for r in read],
            "cols": {i: {"head": c["head"]} for i, c in enumerate(l["columns"])}, "heading": 0, "rows": {r["row"] - 1: r["cells"] for r in rows}}
    with imports._lock:
        imports.pending[who] = item
    fields = [f for f in [*imports.FIELDS, *sorted(team)] if any(f in r for r in read)] + (["fin_date"] if not any("fin_date" in r for r in read) else [])
    return {"token": item["token"], "filename": l["name"], "fields": [{"key": f, "label": imports.label_of(f, known["team"]), "money": f in imports.FIELDS and imports.FIELDS[f][1] == "money"} for f in fields]}
