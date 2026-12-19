"""Vercel entry point: exposes the FastAPI app from app/app.py."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
os.environ.setdefault("DATA_DIR", os.path.join(ROOT, "data"))

from app import app  # noqa: E402,F401
