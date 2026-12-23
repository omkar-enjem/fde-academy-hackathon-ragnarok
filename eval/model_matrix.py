"""Ask every AI question on every model, one model at a time, and score each answer with the official key.

A normal run sends each question to whichever model is free, so a weak model shows only by chance. This shows every weak
pair in one run. Run it on a computer with GROQ_API_KEY in app/.env; the assistant itself need not be running.

Usage: python eval/model_matrix.py                              16 questions on 3 models: 48 requests, about 5 minutes
       python eval/model_matrix.py --compare                    the same, plus 2 free Gemini models and the first OpenRouter one
       python eval/model_matrix.py --ids D2 F5 --models qwen    only these questions, only models with this in the name

--compare needs GEMINI_API_KEY in app/.env, from a Google project without billing. The assistant itself does not use Gemini.
"""
import argparse
import json
import os
import statistics
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app"), os.path.join(ROOT, "tools")]
for stream in (sys.stdout, sys.stderr):     # Windows: a file or a pipe may not accept the rupee sign
    stream.reconfigure(encoding="utf-8", errors="replace")
import app as A  # noqa: E402
import agent  # noqa: E402
import models  # noqa: E402
import score  # noqa: E402

TOKENS_A_MINUTE = 7000      # Groq's free limit is 8,000 for each model
REQUESTS_A_MINUTE = 9       # and 10 requests
GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai/"
GEMINI_MODELS = "gemini-3.5-flash-lite,gemini-3.8-flash"
GEMINI_A_MINUTE = 4         # Google publishes no numbers; users report 5 a minute and 20 a day for Flash, more for Flash-Lite
AFTER_A_LIMIT = 60          # seconds to wait before the next question when a provider says its limit is reached
GIVE_UP = 3                 # failures in a row before a model is left alone, so that a wrong key does not use up the day


class OneModel(models.Models):
    """The assistant's own caller, for one model. It adds the Gemini settings and keeps the provider's error text."""
    error = ""

    def call(self, base, model, key, messages):
        try:
            if base != GEMINI:
                return super().call(base, model, key, messages)
            return self.client(base, key).chat.completions.create(model=model, messages=messages, max_tokens=models.MAX_TOKENS,
                                                                  reasoning_effort="low")
        except Exception as e:
            self.error = " ".join(str(e).replace(key, "[key]").split())[:300]
            raise


def rows_to_test(compare, names):
    rows = [r for r in models.chain() if r[0] != models.OPENROUTER]
    if compare:
        secret = os.environ.get("GEMINI_API_KEY")
        if not secret:
            raise SystemExit("No Gemini key. Add GEMINI_API_KEY to app/.env.")
        rows += [(GEMINI, m.strip(), secret) for m in os.environ.get("GEMINI_MODELS", GEMINI_MODELS).split(",") if m.strip()]
        rows += [r for r in models.chain() if r[0] == models.OPENROUTER][:1]
    return [r for r in rows if not names or any(n in r[1] for n in names)]


def run(row, questions, key, results, say):
    """All questions on one model, spaced out to stay inside its free limits."""
    bot = agent.Assistant(A.CHUNKS, os.path.join(A.DATA_DIR, "database", "lanesure_claims.db"))
    bot.models = OneModel([row])
    groq, failed = "groq.com" in row[0], 0
    for n, q in enumerate(questions):
        if failed == GIVE_UP:
            results[(q["id"], row[1])] = {"state": "not asked", "why": "the model kept failing", "reply": None, "ms": None, "requests": 0, "tokens": 0}
            continue
        began = time.time()
        s = bot.graph.invoke({"question": q["question"], "user": q["user"], "conversation_id": None})
        r, tries = s["result"], (s.get("ai") or {}).get("tries", [])
        last = tries[-1] if tries else {"result": "no try", "ms": 0}
        ok, why = score.check(key[q["id"]]["expect"], r)
        if last["result"] == "unusable reply":
            state = "caught"
        elif last["result"] != "ok":
            state = "no reply"
        else:
            state = "yes" if ok else "WRONG"
        results[(q["id"], row[1])] = {"state": state, "why": f"{last['result']}. {bot.models.error}" if state == "no reply" else why, "reply": r, "ms": last["ms"],
                                      "requests": len(tries), "tokens": sum((t.get("tokens_in") or 0) + (t.get("tokens_out") or 0) for t in tries)}
        failed = failed + 1 if state == "no reply" else 0
        say(f"{row[1]}: {n + 1}/{len(questions)} {q['id']} {state}" + (f" ({bot.models.error})" if state == "no reply" else ""))
        if n + 1 < len(questions) and failed < GIVE_UP:
            pause = 60 / (GEMINI_A_MINUTE if row[0] == GEMINI else REQUESTS_A_MINUTE)
            if groq:
                pause = max(pause, results[(q["id"], row[1])]["tokens"] * 60 / TOKENS_A_MINUTE)
            if "429" in last["result"]:
                pause = AFTER_A_LIMIT + time.time() - began
                bot.models.resting.clear()
            time.sleep(max(0, pause - (time.time() - began)))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--compare", action="store_true", help="also test Gemini and OpenRouter")
    p.add_argument("--models", nargs="*", default=[])
    p.add_argument("--ids", nargs="*", default=[])
    p.add_argument("--questions", default=os.path.join(ROOT, "scenarios", "questions.jsonl"))
    p.add_argument("--key", default=os.path.join(ROOT, "scenarios", "key.jsonl"))
    a = p.parse_args()

    rows = rows_to_test(a.compare, a.models)
    if not rows:
        raise SystemExit("No model to test. Add GROQ_API_KEY to app/.env.")
    load = lambda f: [json.loads(line) for line in open(f, encoding="utf-8") if line.strip()]
    key = {k["id"]: k for k in load(a.key)}
    questions = []
    for q in load(a.questions):
        s = {"question": q["question"], "user": q["user"], "conversation_id": None}
        if q.get("conversation_id"):      # a follow-up needs the question before it
            continue
        if q["id"] in key and (not a.ids or q["id"] in a.ids) and not A.ASSISTANT.guard(s).get("result") and A.ASSISTANT.route(s)["intent"] == "rag":
            questions.append(q)
    print(f"{len(questions)} questions on {len(rows)} models: {len(questions) * len(rows)} requests, {len(questions)} for each model. "
          "Free plans allow a day: Groq 100 for each model, OpenRouter 50 in all, Gemini Flash about 20.", flush=True)

    results, lock = {}, threading.Lock()

    def say(text):
        with lock:
            print(text, file=sys.stderr, flush=True)
    threads = [threading.Thread(target=run, args=(row, questions, key, results, say)) for row in rows]      # the limits are per model
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    def seconds(rs, how):
        """Only answers that came back count, so a model that failed at once does not look fast."""
        ms = [r["ms"] for r in rs if r["ms"] and r["state"] in ("yes", "WRONG", "caught")]
        return f"{how(ms) / 1000:.1f} s" if ms else "-"

    names = [r[1] for r in rows]
    print("\n| Question | " + " | ".join(names) + " |\n|---|" + "---|" * len(names))
    for q in questions:
        print(f"| {q['id']} | " + " | ".join(results[(q["id"], m)]["state"] for m in names) + " |")
    for label, value in (("Right", lambda rs: f"{sum(r['state'] == 'yes' for r in rs)} of {len(rs)}"),
                         ("Middle time", lambda rs: seconds(rs, statistics.median)),
                         ("Average time", lambda rs: seconds(rs, statistics.mean)),
                         ("Slowest", lambda rs: seconds(rs, max)),
                         ("Requests", lambda rs: str(sum(r["requests"] for r in rs))),
                         ("Tokens", lambda rs: f"{sum(r['tokens'] for r in rs):,}")):
        print(f"| {label} | " + " | ".join(value([results[(q["id"], m)] for q in questions]) for m in names) + " |")
    print("\nWRONG: a user would have seen it. caught: the assistant noticed and would ask the next model. no reply: a limit or an error.\nTimes count only the answers that came back.")
    for q in questions:
        for m in names:
            r = results[(q["id"], m)]
            if r["state"] not in ("yes", "not asked"):
                print(f"\n{q['id']} on {m}: {r['state']} ({r['why']})\n  {q['question']}"
                      + ("" if r["state"] == "no reply" else "\n  " + json.dumps(r["reply"], ensure_ascii=False)))


if __name__ == "__main__":
    main()
