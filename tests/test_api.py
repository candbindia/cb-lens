"""API safety checks. Needs the server on :8000 with the local test logins."""
import json, urllib.request, urllib.error
BASE = "http://127.0.0.1:8000/api"
fails = 0
def call(path, method="GET", body=None, token=None, raw=False):
    req = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **({"Authorization": "Bearer " + token} if token else {})})
    try:
        with urllib.request.urlopen(req) as r:
            d = r.read(); return r.status, d if raw else json.loads(d)
    except urllib.error.HTTPError as e:
        return e.code, e.read()
def check(name, ok, info=""):
    global fails
    print(("PASS " if ok else "FAIL ") + name, info); fails += not ok
login = lambda e, p: call("/login", "POST", {"email": e, "password": p})[1]["token"]
A, M = login("admin@cbci.test", "local-test-admin"), login("member@cbci.test", "local-test-member")
for path in ["/me", "/snapshot", "/ipo", "/companies/100", "/views", "/admin"]:
    check("no token refused " + path, call(path)[0] == 401)
check("forged token refused", call("/me", token=A[:-4] + "0000")[0] == 401)
for path, method, body in [("/admin", "GET", None), ("/admin/users", "POST", {"email": "x@y.zz", "role": "admin"}),
                           ("/admin/thresholds", "POST", {}), ("/columns/abc", "DELETE", None), ("/codissia/1/link", "POST", {"cin": "X"}), ("/admin/conflicts", "POST", {"use": "file", "ids": [1]})]:
    check("member blocked from " + path, call(path, method, body, M)[0] == 403)
check("member cannot export", call("/export", "POST", {"ids": [1]}, M)[0] == 403)
cid = call("/ipo", token=A)[1]
cid = next(r["company_id"] for r in cid if r["company_id"])
co = call(f"/companies/{cid}", token=M)[1]["company"]
patch = lambda ch: call(f"/companies/{cid}", "PATCH", {"version": call(f"/companies/{cid}", token=M)[1]["company"]["version"], "changes": ch}, M)[0]
check("CIN not editable", patch({"cin": "HACK"}) == 400)
check("unknown field refused", patch({'name" = name, "cin': "x"}) == 400)
check("text in a number refused", patch({"revenue": "lots"}) == 400)
check("empty name refused", patch({"name": ""}) == 400)
check("stale version refused", call(f"/companies/{cid}", "PATCH", {"version": -1, "changes": {"city": "x"}}, M)[0] == 409)
check("peer basis switch ignores unknown tag", call(f"/companies/{cid}?basis=nope", token=M)[0] == 200)
check("unknown company is 404", call("/companies/999999999", token=M)[0] == 404)
for p in ["/..%2f..%2fbackend%2fschema.sql", "/%2e%2e/%2e%2e/backend/schema.sql"]:
    try: status = urllib.request.urlopen("http://127.0.0.1:8000" + p).status
    except urllib.error.HTTPError as e: status = e.code
    check("cannot read server files " + p, status == 404, status)
for i in range(9): status = call("/login", "POST", {"email": "nobody@cbci.test", "password": "wrong"})[0]
check("repeated wrong passwords are slowed", status == 429, status)
print("FAILED" if fails else "ALL PASSED")
