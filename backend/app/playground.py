"""The Playground: a person's own copy of a list. Every column and row is kept, nobody else can open it, and it never changes the main data.
What the app knows about a company isn't copied here: only which company it is, so the screen always shows today's figures."""
from fastapi import HTTPException
from psycopg.types.json import Jsonb

from . import imports, matching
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
