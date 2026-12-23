"""Calls to the free AI models: which model answers, how long it may take, and what each call used.

The models are tried in order. A model that fails makes the next one start at once. A model that is only slow keeps
running while the next one starts, and the first usable reply wins. Groq's free plan allows few tokens a minute for each
model, so several Groq models take turns, and a short wait for one of them is preferred to a slow model. Everything stops at DEADLINE seconds, so an answer
always leaves inside the 60 seconds that hackathon/API.md allows.

Order: Groq, then Gemini, then OpenRouter. A provider is left out when its key is not set.
"""
import os
import queue
import threading
import time

from openai import BadRequestError, OpenAI

OPENROUTER = "https://openrouter.ai/api/v1"
GROQ = "https://api.groq.com/openai/v1"
GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai/"
FREE_MODELS = "nvidia/nemotron-3.5-super-vl:free,nvidia/nemotron-3-ultra-550b-a55b:free,recursive/flint-v1.1:free"
GROQ_MODELS = "openai/gpt-oss-120b,qwen/qwen3.8-27b,openai/gpt-oss-20b"
GEMINI_MODELS = "gemini-3.5-flash-lite"      # gemini-3.8-flash gave no reply in our test (EVALUATION.md)
# Models on the free tier of https://ai.google.dev/gemini-api/docs/pricing. Others, such as gemini-4-argon, cost money.
GEMINI_FREE = {"gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"}
DEADLINE = 45.0      # seconds for all tries of one question together
START_NEXT = 8.0     # seconds to wait for a slow model before the next one starts as well
REST = 60.0          # seconds a rate-limited model rests when the provider does not say how long
SHORT_WAIT = 6.0     # seconds worth waiting for a fast model to be free again, rather than asking a slow one
MAX_TOKENS = 2000    # a reasoning model spends part of this before it writes the answer
GROQ_MAX_TOKENS = 800    # Groq can count this whole allowance against the minute; its replies use under 200


def is_free(base, model):
    """START_HERE rule 2: free tiers only. On OpenRouter only an ID that ends in :free costs nothing. On Gemini only the listed
    models are free, and only with a key from a Google project without billing, which the code cannot see."""
    if "googleapis.com" in base:
        return model in GEMINI_FREE
    return "openrouter.ai" not in base or model.endswith(":free") or model == "openrouter/free"


def chain():
    """[(base_url, model, key)] in the order to try. Entries without a key, and models that are not free, are left out."""
    env = os.environ.get
    rows = [m.strip().split("|") for m in env("LLM_CHAIN", "").split(",") if m.count("|") == 2]
    if not rows:
        rows = [[GROQ, m.strip(), "GROQ_API_KEY"] for m in env("GROQ_MODELS", GROQ_MODELS).split(",") if m.strip()]
        rows += [[GEMINI, m.strip(), "GEMINI_API_KEY"] for m in env("GEMINI_MODELS", GEMINI_MODELS).split(",") if m.strip()]
        rows += [[OPENROUTER, m.strip(), "OPENROUTER_API_KEY"] for m in env("OPENROUTER_MODELS", FREE_MODELS).split(",") if m.strip()]
    out = []
    for base, model, key in rows:
        secret = "none" if key == "NONE" else env(key, "")
        if secret and is_free(base, model):
            out.append((base, model, secret))
    return out


def retry_after(error):
    """Seconds the provider asks us to wait, or None."""
    try:
        return max(0.0, float(error.response.headers["retry-after"]))
    except (AttributeError, KeyError, ValueError):
        return None


class Models:
    def __init__(self, rows=None):
        self.rows = rows       # a fixed [(base_url, model, key)], for tests; otherwise the settings decide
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
            extra = {"reasoning_effort": "low", "seed": 1}      # the seed makes repeated answers more alike
        elif "googleapis.com" in base:
            extra = {"reasoning_effort": "low"}
        ask = self.client(base, key).chat.completions.create
        body = {"model": model, "messages": messages, "temperature": 0, "max_tokens": GROQ_MAX_TOKENS if "groq.com" in base else MAX_TOKENS}
        if "googleapis.com" in base:
            del body["temperature"]      # Google advises leaving it at its default for these models
        try:
            return ask(**body, **extra)
        except BadRequestError:
            if not extra:
                raise
            return ask(**body)

    def pick(self, left):
        """(model to try next, seconds until it is free). `left` is in the order of the chain. When Groq is at its limit, Gemini is
        asked at once; only OpenRouter is slow enough to be worth a short wait for one of the others."""
        waits = [(m, self.resting.get(m[1], 0) - time.monotonic()) for m in left]
        ready = next((m for m, w in waits if w <= 0), None)
        if ready and ready[0] != OPENROUTER:
            return ready, 0.0
        if ready:       # only a slow model is free: is a fast one free again in a moment?
            waits = [(m, w) for m, w in waits if m[0] != OPENROUTER and w <= SHORT_WAIT]
        return min(waits, key=lambda x: x[1]) if waits else (ready, 0.0)

    def ask(self, messages, usable, rows=None, deadline=None):
        """(reply text or None, record). `usable(text)` says whether a reply can be used. `rows` and `deadline` replace the
        usual models and time limit."""
        now = time.monotonic
        began = last_start = now()
        order = rows or self.rows or chain()
        done, tries, left = queue.Queue(), [], list(order)

        def start(entry):
            base, model, key = entry
            t = {"model": model, "result": "still running", "ms": None, "tokens_in": None, "tokens_out": None, "cost": None}
            tries.append(t)

            def work():
                t0, text, again = now(), None, False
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
                        wait = retry_after(e)
                        again = wait is not None
                        self.resting[model] = now() + (REST if wait is None else wait)
                t.update(ms=round((now() - t0) * 1000), result=result)
                done.put((entry, t, text, again))
            threading.Thread(target=work, daemon=True).start()

        text, winner, running, start_next = None, None, 0, True
        while not winner:
            remaining = (deadline or DEADLINE) - (now() - began)
            entry, wait = self.pick(left) if left else (None, 0.0)
            if remaining <= 0 or (not running and (entry is None or wait >= remaining)):
                break
            if entry and start_next and wait <= 0:
                left.remove(entry)
                start(entry)
                running, start_next, last_start = running + 1, False, now()
                continue
            timeout = remaining
            if entry:
                timeout = min(remaining, wait if start_next else max(0.0, START_NEXT - (now() - last_start)))
            try:
                entry, t, reply, again = done.get(timeout=timeout)
            except queue.Empty:
                start_next = True
                continue
            running -= 1
            if t["result"] == "ok":
                text, winner = reply, t
            else:
                start_next = True
                if again and sum(x["model"] == entry[1] for x in tries) < 2:      # one more turn after its wait
                    left = [m for m in order if m in left or m == entry]
        record = {"model": winner["model"] if winner else None, "tries": [dict(t) for t in tries]}
        return text, record
