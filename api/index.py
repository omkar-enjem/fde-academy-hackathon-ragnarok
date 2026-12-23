"""Vercel entry point: exposes the FastAPI app from app/app.py.

Vercel may hand the function a path with a prefix (for example /api/index/ask after the rewrite in vercel.json),
so a thin ASGI wrapper maps the request back to the app's own routes."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
os.environ.setdefault("DATA_DIR", os.path.join(ROOT, "data"))

from app import app as fastapi_app  # noqa: E402

ROUTES = ("/login", "/logout", "/page-ask", "/openapi.json", "/health", "/docs", "/ask", "/redoc")


async def app(scope, receive, send):
    if scope["type"] in ("http", "websocket"):
        path = scope.get("path", "/") or "/"
        new = path
        for r in ROUTES:
            if path == r or path.endswith(r) or path.endswith(r + "/"):
                new = r
                break
        else:
            if path.startswith("/api"):
                new = "/"
        if new != path:
            scope = dict(scope, path=new, raw_path=new.encode(), root_path="")
    await fastapi_app(scope, receive, send)
