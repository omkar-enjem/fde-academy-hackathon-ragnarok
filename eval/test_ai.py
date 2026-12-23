"""AI step test, with stand-in models: no key and no internet needed. Run: python eval/test_ai.py"""
import json
import os
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(ROOT)
for k in ("LLM_CHAIN", "OPENROUTER_MODELS", "GROQ_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY", "GEMINI_MODELS", "GROQ_MODELS"):
    os.environ[k] = ""          # app/.env must not add real models to this test
import app as A  # noqa: E402
import agent  # noqa: E402
import models  # noqa: E402

for k in ("LLM_CHAIN", "OPENROUTER_MODELS", "GROQ_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY", "GEMINI_MODELS", "GROQ_MODELS"):
    os.environ.pop(k)
agent.LOG = os.path.join(tempfile.mkdtemp(), "answers.jsonl")
STAFF = {"id": "ST-003", "role": "claims_executive"}
SEEN = []
GOOD = json.dumps({"answer": "No, the wording sets no limit.", "value": "no", "cite": [0]})


def reply(name):
    """What the stand-in model answers: "say-50000" gives the value 50000, anything else gives GOOD."""
    if name == "broken":
        return "hello"
    value = name[4:] if name.startswith("say-") else None
    return json.dumps({"answer": f"It is {value}.", "value": int(value) if value.isdigit() else value, "cite": [0]}) if value else GOOD


class FakeModel(BaseHTTPRequestHandler):
    """The model name says how it behaves: ok, slow-N (N seconds), busy (429), broken (not JSON), limited (429 once, free again after 1 s), strict (rejects settings)."""

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        name = body["model"]
        SEEN.append(body)
        if name.startswith("slow"):
            time.sleep(float(name.split("-")[1]))
        code = 429 if name == "busy" or (name == "limited" and len([b for b in SEEN if b["model"] == name]) == 1) else 400 if name == "strict" and "reasoning_effort" in body else 200
        out = {"id": "x", "object": "chat.completion", "created": 0, "model": name,
               "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": reply(name)}}],
               "usage": {"prompt_tokens": 1200, "completion_tokens": 40, "total_tokens": 1240, "cost": 0}}
        raw = json.dumps(out if code == 200 else {"error": {"message": name}}).encode()
        try:
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            if name == "limited":
                self.send_header("retry-after", "1")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        except OSError:
            pass

    def log_message(self, *a):
        pass


def bot(*names):
    os.environ["LLM_CHAIN"] = ",".join(f"{URL}|{n}|NONE" for n in names)
    SEEN.clear()
    return agent.Assistant(A.CHUNKS, os.path.join(A.DATA_DIR, "database", "lanesure_claims.db"))


def last():
    return json.loads(open(agent.LOG, encoding="utf-8").read().splitlines()[-1])


def sent():
    return SEEN[-1]["messages"][1]["content"]


def free_models_only():
    os.environ.pop("LLM_CHAIN", None)
    os.environ.update(OPENROUTER_API_KEY="k", OPENROUTER_MODELS="a/b:free,google/gemini-2.5-flash-lite")
    assert [m for _, m, _ in models.chain()] == ["a/b:free"]
    del os.environ["OPENROUTER_MODELS"]
    assert len(models.chain()) == 3 and all(m.endswith(":free") for _, m, _ in models.chain())
    os.environ["GROQ_API_KEY"] = "k"
    assert [c[0] for c in models.chain()] == [models.GROQ] * 3 + [models.OPENROUTER] * 3
    os.environ["GEMINI_API_KEY"] = "k"
    assert [c[0] for c in models.chain()] == [models.GROQ] * 3 + [models.GEMINI] * 2 + [models.OPENROUTER] * 3
    os.environ["GEMINI_MODELS"] = "gemini-4-argon,gemini-3.8-flash,gemini-3.1-pro-preview"
    assert [m for b, m, _ in models.chain() if b == models.GEMINI] == ["gemini-3.8-flash"]
    os.environ["GROQ_MODELS"] = ","          # how to switch Groq off for a try
    assert [c[0] for c in models.chain()] == [models.GEMINI] + [models.OPENROUTER] * 3
    for k in ("GROQ_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY", "GEMINI_MODELS", "GROQ_MODELS"):
        del os.environ[k]
    assert models.chain() == []
    return "a paid model is skipped even if someone lists it; Groq, then Gemini, then OpenRouter"


def failures_move_on():
    b = bot("busy", "broken", "ok")
    r = b.ask("Is there a cap on Engine Protect?", STAFF, log=True)
    row = last()
    assert r["value"] == "no" and row["model"] == "ok" and len(row["tries"]) == 3 and row["ms"] < 3000, row
    assert row["tries"][2]["tokens_in"] == 1200 and row["tries"][2]["cost"] == 0, row
    b.ask("Is there a limit on Engine Protect?", STAFF, log=True)
    assert last()["tries"][0]["model"] == "broken", "a rate-limited model goes last"
    return "busy and broken models cost no waiting; the busy one then goes last"


def slow_model_is_overtaken():
    models.START_NEXT = 0.3
    r = bot("slow-3", "ok").ask("Is there a cap on Engine Protect?", STAFF, log=True)
    row = last()
    assert r["value"] == "no" and row["model"] == "ok" and row["ms"] < 2000, row
    assert row["tries"][0]["result"] == "still running", row
    return f"answered in {row['ms'] / 1000:.1f} s although the first model takes 3 s"


def waits_for_a_fast_model():
    """A fast model that is free again in a moment is worth more than a slow one; a long rest is not waited for."""
    m = models.Models()
    fast, fast2, slow = (models.GROQ, "fast", "k"), (models.GROQ, "fast2", "k"), (models.OPENROUTER, "slow:free", "k")
    now = time.monotonic()
    m.resting = {"fast": now + 3}
    assert m.pick([fast, fast2, slow]) == (fast2, 0.0)
    entry, wait = m.pick([fast, slow])
    assert entry == fast and 2 < wait <= 3, (entry, wait)
    m.resting = {"fast": now + 30}
    assert m.pick([fast, slow]) == (slow, 0.0)
    assert m.pick([fast])[0] == fast
    gemini = (models.GEMINI, "gemini", "k")
    m.resting = {"fast": now + 3}
    assert m.pick([fast, gemini, slow]) == (gemini, 0.0), "Gemini steps in at once when Groq is at its limit"
    m.resting = {"fast": now + 30, "gemini": now + 3}
    assert m.pick([fast, gemini, slow])[0] == gemini
    m.resting = {"fast": now + 30, "gemini": now + 30}
    assert m.pick([fast, gemini, slow]) == (slow, 0.0)
    r = bot("limited").ask("Is there a cap on Engine Protect?", STAFF, log=True)
    row = last()
    assert r["value"] == "no" and len(row["tries"]) == 2 and 900 < row["ms"] < 2500, row
    return f"a model that asked for 1 s was asked again and answered after {row['ms'] / 1000:.1f} s"


def time_limit_holds():
    models.START_NEXT, models.DEADLINE = 0.2, 1.0
    t = time.time()
    r = bot("slow-4", "slow-5", "slow-6").ask("Is there a cap on Engine Protect?", STAFF, log=True)
    took = time.time() - t
    models.START_NEXT, models.DEADLINE = 8.0, 45.0
    assert took < 2 and "model unavailable" in r["answer"] and last()["answered_by"] == "no AI reply", (took, r)
    assert models.DEADLINE + 5 < 60
    return f"three stuck models, limit set to 1 s for the test, stopped after {took:.1f} s"


def strict_model_is_asked_again():
    m = models.Models()
    seen = []

    class Client:
        class chat:
            class completions:
                @staticmethod
                def create(**kw):
                    seen.append(kw)
                    if "reasoning_effort" in kw:
                        import httpx
                        raise models.BadRequestError("no", response=httpx.Response(400, request=httpx.Request("POST", "http://x")), body=None)
                    return "reply"
    m.client = lambda base, key: Client
    assert m.call(models.GROQ, "openai/gpt-oss-120b", "k", []) == "reply" and len(seen) == 2
    seen.clear()
    m.call(models.GEMINI, "gemini-3.8-flash", "k", [])
    assert seen[0]["reasoning_effort"] == "low" and "seed" not in seen[0] and "temperature" not in seen[0], seen[0]
    return "a model that rejects the short-reasoning setting is asked without it"


def saved_answers_stay_private():
    b = bot("ok")
    q = "Is there a cap on Engine Protect?"
    first = b.ask(q, STAFF, log=True)
    again = b.ask("  is there a cap on ENGINE PROTECT", STAFF, log=True)
    assert again == first and len(SEEN) == 1 and last()["answered_by"] == "saved answer" and last()["ms"] < 100
    again["sources"].append("changed by the caller")
    assert b.ask(q, STAFF, log=True) == first
    n = len(SEEN)
    for user in ({"id": "ST-004", "role": "claims_executive"}, {"id": "ST-003", "role": "claims_manager"}, {"id": "CU-10020", "role": "customer"}):
        b.ask(q, user, log=True)
        n += 1
        assert len(SEEN) == n, user
    b = bot("broken")
    b.ask(q, STAFF, log=True); b.ask(q, STAFF, log=True)
    assert len(SEEN) == 2, "a failed answer is not saved"
    return "same user and role only; failures are not saved"


def wording_beats_manual():
    b = bot("ok")
    labelled = [c for c in A.CHUNKS if c.get("no_effect")]
    assert [c["locator"] for c in labelled] == ["section 6.4"], labelled
    for q in ("Is there a rupee cap on what the Engine Protect add-on pays for water damage to the engine?",
              "What is the maximum LaneSure pays under Engine Protect if water gets into the engine?",
              "My engine is flooded and I have Engine Protect. Is the payment limited to an amount?",
              "Does Engine Protect stop at Rs 50,000 per claim?"):
        r = b.ask(q, STAFF, log=True)
        x = sent()
        assert "clause P1" in x and "clause P2" in x, q
        assert "Engine Protect pays for water entering the engine up to" not in x, q
        assert "section 6.4" in r["answer"] and "the wording prevails" in r["answer"], (q, r)
        assert not any("6.4" in src for src in r["sources"])
        assert "section 6.4" not in b.ask(q, {"id": "CU-10020", "role": "customer"})["answer"], q
    return "the manual's 50,000 never reaches the model; staff are told why, in 4 different wordings"


def no_limit_is_an_answer():
    fact = "states no rupee limit"
    q = "Is there a rupee cap on what the Engine Protect add-on pays for water damage to the engine?"
    b = bot("ok")
    for text, want in ((q, True), ("Does Engine Protect stop at Rs 50,000 per claim?", True),
                       ("Is there a limit on what the Consumables add-on pays?", False),       # clause C4A caps it
                       ("What is the most LaneSure reimburses for towing inside Mumbai city?", False),
                       ("What is the compulsory deductible for a fully electric car?", False)):
        b.ask(text, STAFF)
        assert (fact in sent()) is want, (text, sent()[-400:])
    assert bot("say-not_found", "ok").ask(q, STAFF)["value"] == "no"
    assert bot("say-no cap").ask(q, STAFF)["value"] == "no", "the reply of the 105-point run"
    assert bot("say-not_found", "ok").ask("What is the compulsory deductible for a fully electric car?", STAFF)["value"] == "not_found"
    v = agent.Assistant.short_value
    for val, answer, out in ((False, "No.", "no"), (True, "Yes.", "yes"), ("No cap", "No, there is no cap.", "no"), ("No.", "x", "no"),
                             ("not_found", "No, the documents do not say.", "not_found"), ("No rule found", "No rule covers it.", "not_found"),
                             ("30%", "No, 30%.", "no"), (3000, "Up to 3000.", 3000), (None, "No.", "no")):
        assert v(val, answer, q) == out, (val, answer, v(val, answer, q))
    assert v("no claim bonus", "It is lost.", "What do I lose after a claim?") == "no claim bonus"
    return "\"no limit\" is told apart from \"not in the documents\"; true/false and phrases become yes or no"


def short_answers_and_sources():
    """Kinds of slip that free models make, whatever the question."""
    v = agent.Assistant.short_value
    much, does = "Mere claim mein tyre pe depreciation kitna katega agar Nil Dep hai?", "Does the add-on cover tyres?"
    for val, answer, q, out in (("50% (Schedule A)", "x", much, "50%"), (0.5, "Tyres are cut by 50%.", much, "50%"), ("50 percent", "x", much, "50%"),
                                ("yes", "Haan, 50% katega.", much, "50%"), ("no", "It is 30% or 50%.", much, "no"),
                                ("up to ₹2,500 per claim", "x", much, 2500), ("within 48 hours of the loss", "x", "How soon?", "48 hours"),
                                ("35% or 40%", "x", much, "35% or 40%"), ("No, tyres stay out", "No.", does, "no"), (48, "48 hours", "How soon?", 48)):
        assert v(val, answer, q) == out, (val, answer, v(val, answer, q))
    # a circular that rests on a manual section brings that section; numbers sent as text still count
    b = bot("ok")
    q = "I have lost my RC book. What can I give LaneSure instead for my claim?"
    hits = b.retrieve(q, "customer")
    n = next(i for i, c in enumerate(hits) if "2026-17" in c["file"])
    for cite in ([n], [str(n)], f"[{n}]"):
        got = [c["locator"] for c in b.cited(cite, "DigiLocker is accepted.", q, hits)]
        assert got[0] == "paragraph 1" and "section 3.4" in got, (cite, got)
    # an item the add-on leaves out
    for text in (much, "How much depreciation is cut on a battery if I have Nil Depreciation?"):
        r = bot("say-0%", "say-50%").ask(text, STAFF)
        assert r["value"] == "50%" and "changes nothing for it" in sent(), (text, r)
    b = bot("ok"); b.ask("How much depreciation is cut on a door under Nil Depreciation?", STAFF)
    assert "changes nothing for it" not in sent()
    return "extra words, 0.5 for 50%, yes to \"how much\", a missing section, 0% for tyres under Nil Depreciation"


def replaced_limit_is_not_used():
    for q in ("Up to what garage estimate can a collision claim be assessed on photographs today, without a physical survey?",
              "What is the photo assessment limit for collision claims now?",
              "A collision estimate is Rs 55,000. What is the highest estimate that needs no physical survey?"):
        r = bot("say-50000", "say-60000").ask(q, STAFF)
        assert r["value"] == 60000 and any("2026-43" in s for s in r["sources"]), (q, r)
        assert "with ₹60,000" in sent(), q
    # still the right figure for a flood claim, and for a day before the circular started
    assert bot("say-50000", "say-60000").ask("Up to what estimate can a flood claim be assessed on photographs?", STAFF)["value"] == 50000
    r = bot("say-50000", "say-60000").ask("Up to what estimate could a collision claim be assessed on photographs on 1 November 2026?", STAFF)
    assert r["value"] == 50000 and "Checked: Circular" not in sent(), r
    assert bot("say-50000").ask("What is the photo assessment limit for collision claims now?", STAFF)["value"] == 50000, "used if no other comes"
    return "a model that gives the old figure is passed over, in 3 phrasings; flood claims and earlier dates keep it"


def replacing_covers_new_text():
    base = {"status": "in_force", "insurer": "LaneSure"}
    rows = [dict(base, doc_type="circular", file="c", locator="paragraph 1", text="1. With effect from 1 May 2026, a theft claim is paid without "
                 "a police verification letter when the amount is up to ₹20,000. This replaces the limit in SOP section 9 for theft claims."),
            dict(base, doc_type="sop", file="s", locator="section 9", text="9. A police verification letter is needed above ₹15,000."),
            dict(base, doc_type="faq", file="f", locator="para 1", text="Theft: a police verification letter is needed for an amount above ₹15,000."),
            dict(base, doc_type="manual", file="m", locator="section 7.3", text="7.3 Towing is paid up to ₹15,000.")]
    A.ingest.label_replaced(rows)
    assert rows[0]["replaces"]["old"] == [15000] and rows[0]["replaces"]["new"] == [20000], rows[0]
    assert [bool(r.get("replaced_by")) for r in rows[1:]] == [True, True, False], rows
    return "a made-up circular on theft claims is handled the same way"


def rule_covers_new_text():
    """Made-up clauses: the label follows Manual 2.1, not one clause number."""
    base = {"status": "in_force", "insurer": "LaneSure"}
    rows = [dict(base, doc_type="addon_wording", file="w.pdf", text="General terms. Key Loss add-on (code KL)"),
            dict(base, doc_type="addon_wording", file="w.pdf", text="Q1 LaneSure pays for lost keys. Tyre Guard add-on (code TG)"),
            dict(base, doc_type="addon_wording", file="w.pdf", text="T1 LaneSure pays for tyres up to ₹9,000."),
            dict(base, doc_type="sop", file="s", text="Key Loss is paid up to Rs 5,000."),
            dict(base, doc_type="faq", file="f", text="Tyre Guard pays up to ₹9,000."),
            dict(base, doc_type="manual", file="m", text="7.3 LaneSure reimburses towing up to ₹3,000 per claim.")]
    A.ingest.label_addons(rows); A.ingest.label_no_effect(rows)
    assert [r.get("addon") for r in rows[:3]] == [None, "Key Loss", "Tyre Guard"], rows
    assert [bool(r.get("no_effect")) for r in rows[3:]] == [True, False, False], rows
    return "a limit missing from the wording is set aside; one the wording states, and towing, still count"


def towing_still_from_manual():
    b = bot("ok")
    b.ask("What is the most LaneSure reimburses for towing a car to a garage after an accident inside Mumbai city?", STAFF, log=True)
    assert "7.3 LaneSure reimburses towing up to ₹3,000" in sent()
    return "a manual rule on something the wording does not cover still reaches the model"


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeModel)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    URL = f"http://127.0.0.1:{server.server_port}/v1"
    failed = 0
    for test in (free_models_only, failures_move_on, slow_model_is_overtaken, waits_for_a_fast_model, time_limit_holds, strict_model_is_asked_again,
                 saved_answers_stay_private, wording_beats_manual, no_limit_is_an_answer, short_answers_and_sources,
                 replaced_limit_is_not_used, replacing_covers_new_text, rule_covers_new_text, towing_still_from_manual):
        try:
            print(f"PASS {test.__name__:28} {test()}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {test.__name__:28} {str(e)[:400]}")
    sys.exit(1 if failed else 0)
