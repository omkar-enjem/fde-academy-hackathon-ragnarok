"""Calls to the free AI models: which model answers, how long it may take, and what each call used.

The models are tried in order. A model that fails makes the next one start at once. A model that is only slow keeps
running while the next one starts, and the first usable reply wins. Everything stops at DEADLINE seconds, so an answer
always leaves inside the 60 seconds that hackathon/API.md allows.
"""
import os
import queue
import threading
import time

from openai import BadRequestError, OpenAI

OPENROUTER = "https://openrouter.ai/api/v1"
GROQ = "https://api.groq.com/openai/v1"
FREE_MODELS = "nvidia/nemotron-3.5-super-vl:free,nvidia/nemotron-3-ultra-550b-a55b:free,recursive/flint-v1.1:free"
GROQ_MODEL = "openai/gpt-oss-120b"
DEADLINE = 45.0      # seconds for all tries of one question together
START_NEXT = 8.0     # seconds to wait for a slow model before the next one starts as well
REST = 60.0          # seconds a rate-limited model goes to the back of the queue
MAX_TOKENS = 2000    # a reasoning model spends part of this before it writes the answer


def is_free(base, model):
    """START_HERE rule 2: free tiers only. On OpenRouter only an ID that ends in :free costs nothing."""
    return "openrouter.ai" not in base or model.endswith(":free") or model == "openrouter/free"


def chain():
    """[(base_url, model, key)] in the order to try. Entries without a key, and paid OpenRouter models, are left out."""
    env = os.environ.get
    rows = [m.strip().split("|") for m in env("LLM_CHAIN", "").split(",") if m.count("|") == 2]
    if not rows:
        rows = [[GROQ, GROQ_MODEL, "GROQ_API_KEY"]]
        rows += [[OPENROUTER, m.strip(), "OPENROUTER_API_KEY"] for m in env("OPENROUTER_MODELS", FREE_MODELS).split(",") if m.strip()]
    out = []
    for base, model, key in rows:
        secret = "none" if key == "NONE" else env(key, "")
        if secret and is_free(base, model):
            out.append((base, model, secret))
    return out


class Models:
    def __init__(self):
        self.clients = {}
        self.resting = {}      # model -> time until which it goes last
        self.lock = threading.Lock()

    def client(self, base, key):
        """One client per provider, so that later questions reuse the open connection."""
        with self.lock:
            if (base, key) not in self.clients:
                self.clients[(base, key)] = OpenAI(base_url=base, api_key=key, timeout=DEADLINE, max_retries=0)
            return self.clients[(base, key)]

    def call(self, base, model, key, messages):
        """One reply from one model, asked to reason briefly. A model that rejects that setting is asked without it."""
        extra = {}
        if "openrouter.ai" in base:
            extra = {"extra_body": {"reasoning": {"effort": "low"}}}
        elif "groq.com" in base and "gpt-oss" in model:
            extra = {"reasoning_effort": "low"}
        ask = self.client(base, key).chat.completions.create
        body = {"model": model, "messages": messages, "temperature": 0, "max_tokens": MAX_TOKENS}
        try:
            return ask(**body, **extra)
        except BadRequestError:
            if not extra:
                raise
            return ask(**body)

    def ask(self, messages, usable):
        """(reply text or None, record). `usable(text)` says whether a reply can be used."""
        now = time.monotonic
        began = now()
        order = sorted(chain(), key=lambda m: self.resting.get(m[1], 0) > now())     # stable: resting models go last
        done, tries, left = queue.Queue(), [], list(order)

        def start():
            base, model, key = left.pop(0)
            t = {"model": model, "result": "still running", "ms": None, "tokens_in": None, "tokens_out": None, "cost": None}
            tries.append(t)

            def work():
                t0, text = now(), None
                try:
                    r = self.call(base, model, key, messages)
                    text = r.choices[0].message.content if r.choices else None
                    result = "ok" if text and usable(text) else "unusable reply"
                    u = r.usage
                    if u:
                        t.update(tokens_in=u.prompt_tokens, tokens_out=u.completion_tokens, cost=getattr(u, "cost", None))
                except Exception as e:
                    result = f"{type(e).__name__} {getattr(e, 'status_code', '') or ''}".strip()
                    if getattr(e, "status_code", None) == 429:
                        self.resting[model] = now() + REST
                t.update(ms=round((now() - t0) * 1000), result=result)
                done.put((t, text))
            threading.Thread(target=work, daemon=True).start()

        text, winner, running = None, None, 0
        while not winner:
            if left and running == 0:
                start(); running += 1
            if running == 0:
                break
            remaining = DEADLINE - (now() - began)
            if remaining <= 0:
                break
            try:
                t, reply = done.get(timeout=min(START_NEXT, remaining) if left else remaining)
            except queue.Empty:
                if left and now() - began < DEADLINE:
                    start(); running += 1
                continue
            running -= 1
            if t["result"] == "ok":
                text, winner = reply, t
            elif left:
                start(); running += 1
        record = {"model": winner["model"] if winner else None, "tries": [dict(t) for t in tries]}
        return text, record
