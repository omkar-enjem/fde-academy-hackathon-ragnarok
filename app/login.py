"""Demo login for the web page: three customers, one claims executive and one claims manager.

It covers the page only. POST /ask stays open, because the hackathon's scorer sends the user in the request
(hackathon/API.md). The login page shows the demo logins to everyone: this shows the roles, it is not security.
The signed-in user is kept in a signed cookie, not in server memory, so it works on Vercel.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time

COOKIE = "lanesure_login"
HOURS = 12

# Passwords are kept as salted scrypt hashes. To change one, run: python app/login.py NEW-PASSWORD
# and paste the line it prints in place of the old one. Change static/login.html too: it shows the password.
ACCOUNTS = {
    "customer1": {"id": "CU-11738", "role": "customer", "name": "Meera Mehta",
        "password": "e4b1f3aafdc444c740306e220407b3cc:4e9ebeb6402c0549fa16774243566e2a038f45c450ac9e54288b6a6425f0b899bd627ed96833c90dcac905921a864f1a8d213068191751860ecdde120a9e8cc1"},
    "customer2": {"id": "CU-10020", "role": "customer", "name": "Priya Naik",
        "password": "09a3e5429a85afb114bcedcfc9e66238:29f4fadf43e5705b64d14722473bd783c73ec2adf9b246573b4adcccfc0967dd3493d7b3263a9d9fd6a799ee350661d9b632dd78a3512273206f6b9269e4311d"},
    "customer3": {"id": "CU-10967", "role": "customer", "name": "Aditya Agarwal",
        "password": "89e9a0bcd3a9097c461752bc9fdeb863:6ae5501582a9c71d9d8641b432fae5b9d6c939731c002bc689084a1209849fc6ea009d92e101094e68cb1e49ba974910da884f901914cea8ec8971c6670ba331"},
    "executive": {"id": "ST-003", "role": "claims_executive", "name": "Divya Reddy",
        "password": "f4c5baab1fcc54c4826db4b2a11f836d:876ce91e13ca98936c8bdd105d9dbad6e25fb6fcb121cdc6ce89bf8aab5c4c5bd87c6b1913f9de4921d7f5f8ab2fe626dc309539a32689686c440c02c1201866"},
    "manager": {"id": "ST-031", "role": "claims_manager", "name": "Lakshmi Fernandes",
        "password": "577ee167826169f42f7aa056a6308cee:8b31e161e7867e2a1d70418ec10258320ea98782865c76ac061ab1b72448eafb693810f6648b0b26a8e3937547033a1ae6a929e72fb95df6287f3239190b83dd"},
}


def _scrypt(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def hash_password(password):
    salt = secrets.token_bytes(16)
    return salt.hex() + ":" + _scrypt(password, salt)


def _signing_key():
    """LOGIN_SECRET if it is set, else a key derived from an AI key the server already has, so that every Vercel
    instance agrees and there is nothing to set up. With neither, a random key: restarting the app logs everyone out."""
    for name in ("LOGIN_SECRET", "GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY"):
        if os.environ.get(name):
            return hmac.new(os.environ[name].encode(), b"lanesure web login v1", hashlib.sha256).digest()
    return secrets.token_bytes(32)


_KEY = _signing_key()


def _sign(body):
    return hmac.new(_KEY, body.encode(), hashlib.sha256).hexdigest()


def check(username, password):
    """The account name if the password is right, else None."""
    name = username.strip().lower()
    account = ACCOUNTS.get(name)
    # An unknown name is hashed too, so that the reply time does not show which names exist.
    salt, expected = (account or next(iter(ACCOUNTS.values())))["password"].split(":")
    right = hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)), expected)
    return name if account and right else None


def make_cookie(name):
    data = json.dumps({"name": name, "until": int(time.time()) + HOURS * 3600})
    body = base64.urlsafe_b64encode(data.encode()).decode()
    return body + "." + _sign(body)


def read_cookie(value):
    """The signed-in user as {id, role, name}, or None if the cookie is missing, changed or too old."""
    body, _, signature = (value or "").partition(".")
    if not hmac.compare_digest(_sign(body).encode(), signature.encode()):
        return None
    data = json.loads(base64.urlsafe_b64decode(body))
    account = ACCOUNTS.get(data["name"])
    if not account or data["until"] < time.time():
        return None
    return {"id": account["id"], "role": account["role"], "name": account["name"]}


if __name__ == "__main__":
    import sys
    print(hash_password(sys.argv[1]))
