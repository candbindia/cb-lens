"""Adding and removing a company by hand, and what a later master file does to it.
Uses its own throwaway database. Run from the project folder; nothing else may use port 8000."""
import json, os, subprocess, sys, tempfile, time, urllib.error, urllib.request
import openpyxl, psycopg
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "postgresql://postgres@127.0.0.1:5433/cbci_add"
with psycopg.connect("postgresql://postgres@127.0.0.1:5433/postgres", autocommit=True) as c:
    c.execute("drop database if exists cbci_add with (force)"); c.execute("create database cbci_add")
sys.path.insert(0, ROOT + "/backend")
env = {**os.environ, "DATABASE_URL": URL, "AUTH_MODE": "local"}; os.environ.update(env)
import load
from app import auth
fails = 0
def check(name, ok, info=""):
    global fails
    print(("PASS " if ok else "FAIL ") + name, info); fails += not ok
def q(sql, *a):
    with psycopg.connect(URL, autocommit=True) as c:
        r = c.execute(sql, a or None); return r.fetchall() if r.description else None
def master(name, rows):
    wb = openpyxl.Workbook(); ws = wb.active; head = [h for _, h, _ in load.FIELDS]; ws.append(head)
    for r in rows: ws.append([r.get(h) for h in head])
    p = f"{tempfile.mkdtemp()}/{name}.xlsx"; wb.save(p); return p
def co(cin, name, **more): return {"CIN / Entity ID": cin, "Legal Entity Name": name, "Status at Registrar": "Active", **more}
OLD, NEW = "U10001TN2020PTC000001", "U29120TZ2019PTC099123"
subprocess.run([sys.executable, "load.py", "--admin", "admin@cbci.test", "--master", master("a", [co(OLD, "ALPHA LIMITED")])], cwd=ROOT + "/backend", env=env, check=True, capture_output=True)
for mail, role in (("admin@cbci.test", "admin"), ("member@cbci.test", "member")):
    q("insert into cbci.app_user(email,role,password_hash) values(%s,%s,%s) on conflict(email) do update set password_hash=excluded.password_hash", mail, role, auth.hash_password("test-pass-1"))
q("insert into cbci.codissia(key,name,entered,fin) values('KOVAIGEARSPRIVATELIMITED#1','Kovai Gears (P) Ltd',false,'{}')")
srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8000"], cwd=ROOT + "/backend", env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
def call(path, method="GET", body=None, token=None, blob=None):
    req = urllib.request.Request("http://127.0.0.1:8000/api" + path, method=method, data=blob if blob is not None else None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **({"Authorization": "Bearer " + token} if token else {})})
    try:
        with urllib.request.urlopen(req) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")
def upload(path):
    t = call("/admin/upload?name=x.xlsx", "POST", token=A, blob=open(path, "rb").read())[1]["token"]; return call("/admin/upload/" + t, "POST", token=A)[0]
try:
    for _ in range(40):
        try: urllib.request.urlopen("http://127.0.0.1:8000/api/config"); break
        except OSError: time.sleep(.25)
    A, M = (call("/login", "POST", {"email": e, "password": "test-pass-1"})[1]["token"] for e in ("admin@cbci.test", "member@cbci.test"))
    add = lambda cin, fields, year="", token=M: call("/companies", "POST", {"cin": cin, "year": year, "fields": fields}, token)
    check("sign-in needed", add(NEW, {"name": "X"}, token=None)[0] == 401)
    check("bad CIN refused", add("HELLO", {"name": "X"})[0] == 400); check("name needed", add(NEW, {"name": " "})[0] == 400)
    check("CIN we have is refused", add(OLD, {"name": "X"})[0] == 409, add(OLD, {"name": "X"})[1])
    check("unknown field refused", add(NEW, {"name": "X", "version": 5})[0] == 400); check("odd year refused", add(NEW, {"name": "X"}, "2999")[0] == 400)
    dataset, since = q("select value #>> '{}' from cbci.setting where key='dataset_id'")[0][0], q("select max(version) from cbci.company")[0][0]
    s, r = add("u29120 tz2019ptc099123", {"name": "Kovai Gears Private Limited", "district": "Nilgris", "revenue": 425000000, "sectors": "Auto"}, "2019"); cid = r.get("id")
    row = q("select cin,source,district,revenue,sectors,inc::text,listed from cbci.company where id=%s", cid)[0]
    check("a member can add; spelling and CIN are tidied", s == 200 and row == (NEW, "team", "Nilgiris", 425000000, ["Auto"], "2019-01-01", "No"), row)
    ch = call(f"/changes?since={since}&dataset={dataset}", token=A)[1]; check("colleagues get the new row", [x["id"] for x in ch["rows"]] == [cid] and ch["removed"] == [])
    check("waiting CODISSIA company is linked by name", q("select company_id from cbci.codissia")[0][0] == cid)
    h = q("select id,user_email from cbci.history where field='created'")[0]; check("history says who added it", h[1] == "member@cbci.test"); check("adding has no undo", call(f"/history/{h[0]}/undo", "POST", token=A)[0] == 400)
    check("member cannot remove", call(f"/companies/{cid}", "DELETE", token=M)[0] == 403)
    old = q("select id from cbci.company where cin=%s", OLD)[0][0]; check("company from a file cannot be removed", call(f"/companies/{old}", "DELETE", token=A)[0] == 400)
    # a file without it, then a file with it
    check("file without it loads", upload(master("b", [co(OLD, "ALPHA LIMITED", City="Ooty")])) == 200); check("company stays", q("select source from cbci.company where id=%s", cid) == [("team",)])
    import datetime as dt
    check("file with it loads", upload(master("c", [co(NEW, "KOVAI GEARS PRIVATE LIMITED", **{"Revenue (INR)": 999, "City": "Coimbatore", "Incorporation Date": dt.datetime(2019, 6, 14)})])) == 200)
    row = q("select id,source,revenue,city,inc::text from cbci.company where cin=%s", NEW)
    check("same company, team's figure kept, gaps filled, exact date in", row == [(cid, "master", 425000000, "Coimbatore", "2019-06-14")], row)
    check("clash is listed under Differences", ("revenue",) in q("select field from cbci.conflict where company_id=%s", cid)); check("now part of the files, so not removable", call(f"/companies/{cid}", "DELETE", token=A)[0] == 400)
    uid = q("select max(id) from cbci.upload")[0][0]; check("undoing that upload makes it hand-added again", call(f"/admin/uploads/{uid}/undo", "POST", token=A)[0] == 200 and q("select source,city from cbci.company where id=%s", cid) == [("team", None)])
    # remove, with everything that points at it
    two = add("AAB-1234", {"name": "Second LLP"})[1]["id"]; call(f"/companies/{two}/figures", "POST", {"figures": [{"metric": "revenue", "year": 0, "value": 5}]}, M)
    q("insert into cbci.ipo_listing(board,company_id,name) values('SME',%s,'x')", two)
    dataset, since = q("select value #>> '{}' from cbci.setting where key='dataset_id'")[0][0], q("select max(version) from cbci.company")[0][0]
    check("admin removes both", [call(f"/companies/{x}", "DELETE", token=A)[0] for x in (cid, two)] == [200, 200] and q("select count(*) from cbci.company")[0][0] == 1)
    check("typed-in figures go, the CODISSIA row and listing stay unlinked", q("select name,company_id from cbci.codissia") == [("Kovai Gears (P) Ltd", None)] and q("select company_id from cbci.ipo_listing") == [(None,)])
    ch = call(f"/changes?since={since}&dataset={dataset}", token=M)[1]; check("colleagues are told", sorted(ch["removed"]) == sorted([cid, two]))
    check("and only once", call(f"/changes?since={ch['version']}&dataset={dataset}", token=M)[1]["removed"] == [])
    check("the same CIN can be added again", add(NEW, {"name": "Kovai Gears Private Limited"})[0] == 200)
finally:
    srv.terminate(); srv.wait()
print("FAILED" if fails else "ALL PASSED")
