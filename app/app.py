"""LaneSure claims desk assistant: POST /ask (contract in hackathon/API.md), and a voice page at /, behind a login.

Run (from the repository folder):
       pip install -r app/requirements.txt
       cp app/.env.example app/.env        then paste at least one free key into app/.env
       python app/app.py
Test:  python tools/runner.py --url http://127.0.0.1:8000/ask --questions scenarios/questions.jsonl --out answers.jsonl
       python tools/score.py --scorecard SCORECARD.md
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# Read app/.env if it exists. A variable already set in the environment wins, so the hidden test's DATA_DIR applies.
_ENV = os.path.join(HERE, ".env")
if os.path.exists(_ENV):
    for _line in open(_ENV, encoding="utf-8-sig"):
        _key, _eq, _val = _line.strip().partition("=")
        if _eq and not _key.startswith("#") and _val.strip():
            os.environ.setdefault(_key.strip(), _val.strip().strip('"').strip("'"))

from typing import Optional  # noqa: E402

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import HTMLResponse, JSONResponse  # noqa: E402
from pydantic import BaseModel  # noqa: E402

import agent  # noqa: E402
import ingest  # noqa: E402
import login  # noqa: E402

DATA_DIR = os.environ.get("DATA_DIR", os.path.join(HERE, "..", "data"))
_t = time.time()
def _fingerprint(d):
    import hashlib
    h = hashlib.sha256()
    for root, _, files in sorted(os.walk(d)):
        for f in sorted(files):
            p = os.path.join(root, f)
            h.update(f"{os.path.relpath(p, d)}|{os.path.getsize(p)}".encode())
    with open(ingest.__file__, "rb") as f:     # a change to the loader or its labels also rebuilds the index
        h.update(f.read().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def _load():
    """Index the documents. A prebuilt index is used only if it was built from exactly these files (names and sizes)
    by this version of the loader."""
    import pickle
    cache = os.path.join(HERE, "cache", "index.pkl")
    fp = _fingerprint(DATA_DIR)
    if os.path.exists(cache):
        try:
            saved = pickle.load(open(cache, "rb"))
            if saved["fingerprint"] == fp:
                return saved["chunks"], saved["report"]
        except Exception:
            pass
    chunks, report = ingest.load_chunks(DATA_DIR)
    try:
        pickle.dump({"fingerprint": fp, "chunks": chunks, "report": report}, open(cache, "wb"))
    except OSError:   # read-only filesystem (Vercel): just keep it in memory
        pass
    return chunks, report


CHUNKS, REPORT = _load()
ASSISTANT = agent.Assistant(CHUNKS, os.path.join(DATA_DIR, "database", "lanesure_claims.db"))
print(f"indexed {len(CHUNKS)} chunks from {len(REPORT)} files in {time.time() - _t:.1f}s")
print("AI models, in order: " + (", ".join(m for _, m, _ in agent.models.chain()) or "none (add a free key to app/.env)"))

app = FastAPI(title="LaneSure claims desk assistant")


@app.middleware("http")
async def strip_prefix(request, call_next):
    """Vercel may route requests through /api/index; map such paths back to the app's own routes."""
    path = request.scope.get("path", "/")
    if path.startswith("/api/index"):
        new = path[len("/api/index"):] or "/"
        request.scope["path"] = new
        request.scope["raw_path"] = new.encode()
    return await call_next(request)


class User(BaseModel):
    id: str
    role: str


class Question(BaseModel):
    question: str
    user: User
    conversation_id: Optional[str] = None


@app.post("/ask")
def ask(q: Question):
    try:
        return ASSISTANT.ask(q.question, {"id": q.user.id, "role": q.user.role}, q.conversation_id, log=True)
    except Exception as e:  # never return a 500 to the caller
        return {"answer": f"Sorry, I couldn't answer that ({type(e).__name__}).", "value": None, "sources": [], "refused": False}


@app.exception_handler(404)
async def not_found(request, exc):
    from fastapi.responses import JSONResponse
    return JSONResponse({"detail": "Not Found", "path": request.url.path}, status_code=404)


@app.get("/health")
def health():
    return {"chunks": len(CHUNKS), "files": len(REPORT)}


class Login(BaseModel):
    username: str
    password: str


class PageQuestion(BaseModel):
    question: str
    conversation_id: str


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    """The voice page for a signed-in user, else the login page."""
    user = login.read_cookie(request.cookies.get(login.COOKIE))
    page = open(os.path.join(HERE, "static", "index.html" if user else "login.html"), encoding="utf-8").read()
    return HTMLResponse(page.replace("/*USER*/null", json.dumps(user)), headers={"Cache-Control": "no-store"})


@app.post("/login")
def log_in(form: Login, request: Request):
    name = login.check(form.username, form.password)
    if not name:
        return JSONResponse({"detail": "Wrong username or password"}, status_code=401)
    reply = JSONResponse({"ok": True})
    https = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
    reply.set_cookie(login.COOKIE, login.make_cookie(name), max_age=login.HOURS * 3600,
                     httponly=True, secure=https, samesite="lax")
    return reply


@app.post("/logout")
def log_out():
    reply = JSONResponse({"ok": True})
    reply.delete_cookie(login.COOKIE)
    return reply


@app.post("/page-ask")
def page_ask(q: PageQuestion, request: Request):
    """The voice page's questions. The ID and role come from the login; the page cannot send them."""
    user = login.read_cookie(request.cookies.get(login.COOKIE))
    if not user:
        return JSONResponse({"detail": "Please log in"}, status_code=401)
    return ask(Question(question=q.question, user=User(id=user["id"], role=user["role"]),
                        conversation_id=f"{user['id']}:{q.conversation_id}"))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
