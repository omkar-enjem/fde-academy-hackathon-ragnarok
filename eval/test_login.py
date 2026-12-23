"""Checks of the web page's login, without an AI key. Run: python eval/test_login.py PASSWORD

PASSWORD is the sample accounts' password. It is not written in this repository. Needs: pip install httpx"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app"), ROOT]
import login  # noqa: E402
from api.index import app  # noqa: E402  the Vercel entry point, so its route table is checked too
from fastapi.testclient import TestClient  # noqa: E402

if len(sys.argv) != 2:
    sys.exit("Usage: python eval/test_login.py PASSWORD")
PASSWORD = sys.argv[1]
failed = 0


def check(what, ok):
    global failed
    failed += not ok
    print(("PASS " if ok else "FAIL ") + what)


def signed_in(name):
    c = TestClient(app)
    assert c.post("/login", json={"username": name, "password": PASSWORD}).status_code == 200, name
    return c


def page_ask(c, question, **extra):
    return c.post("/page-ask", json={"question": question, "conversation_id": "t", **extra})


guest = TestClient(app)
check("a visitor sees the login page", 'id="password"' in guest.get("/").text)
check("a visitor cannot use /page-ask", page_ask(guest, "hi").status_code == 401)
check("a wrong password is refused", guest.post("/login", json={"username": "manager", "password": "x"}).status_code == 401)
check("an unknown name is refused", guest.post("/login", json={"username": "nobody", "password": PASSWORD}).status_code == 401)

for name, account in login.ACCOUNTS.items():
    page = signed_in(name).get("/").text
    check(f"{name} sees the desk as {account['id']}", f'"id": "{account["id"]}", "role": "{account["role"]}"' in page)

OWN = {"customer1": "CL-26-0001184", "customer2": "CL-26-0001358", "customer3": "CL-26-0001330"}
for name in OWN:
    c = signed_in(name)
    for owner, claim in OWN.items():
        r = page_ask(c, f"What is the status of my claim {claim}?").json()
        check(f"{name} asks about {owner}'s claim: {'refused' if r['refused'] else r['value']}", r["refused"] == (name != owner))

siu = "Does the SIU recommend rejecting claim CL-26-0005252?"
check("the executive is refused the SIU finding", page_ask(signed_in("executive"), siu).json()["refused"])
check("the manager gets the SIU finding", not page_ask(signed_in("manager"), siu).json()["refused"])
r = page_ask(signed_in("customer1"), siu, user={"id": "ST-031", "role": "claims_manager"}).json()
check("a customer who sends a manager's ID is still a customer", r["refused"])

good = login.make_cookie("customer1")
body, signature = good.split(".")
check("a changed cookie is refused", login.read_cookie(login.make_cookie("manager").split(".")[0] + "." + signature) is None)
check("odd cookies are refused", not any(login.read_cookie(v) for v in (None, "", "x", ".", "é.é")))
now = time.time
login.time.time = lambda: now() + login.HOURS * 3600 + 5
check("an old cookie is refused", login.read_cookie(good) is None)
login.time.time = now

c = signed_in("manager")
c.post("/logout")
check("logging out brings back the login page", 'id="password"' in c.get("/").text)
r = guest.post("/ask", json={"question": siu, "user": {"id": "ST-031", "role": "claims_manager"}}).json()
check("the scorer's POST /ask still works without a login", not r["refused"])

print("all passed" if not failed else f"{failed} failed")
sys.exit(bool(failed))
