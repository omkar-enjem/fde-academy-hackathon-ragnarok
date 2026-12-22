"""All 53 scenario questions, checked with the official key, without an AI key. Run: python eval/test_all_53.py

37 questions need no AI: their real answers are scored. The other 16 are worded by a model, so a stand-in gives the right
content in the careless forms that free models use, and the scorer must still accept every one:
  - the short answer written many ways ("50% (Schedule A)", 0.5, "yes", nothing at all ...)
  - any single excerpt named as the only source, or none
It cannot show whether a real model reads the clause correctly; eval/model_matrix.py does that.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app"), os.path.join(ROOT, "tools")]
os.chdir(ROOT)
import app as A  # noqa: E402
import score  # noqa: E402

RIGHT = {  # the short answer and a plain reply for each question that a model words
    "A1": ("48 hours", "It must be intimated within 48 hours of the loss."),
    "A2": ("no", "No, tyres are not covered by the add-on."),
    "A3": ("30%", "Fibreglass components are depreciated at 30%."),
    "A4": ("not_found", "The documents give no compulsory deductible for a fully electric car."),
    "D2": ("50%", "Tyre par 50% depreciation katega."),
    "D3": ("no", "No, the bonus is lost after a paid claim; it is not reduced by one slab."),
    "D7": (5000, "LaneSure pays up to ₹5,000 of the ₹6,800."),
    "E6a": ("35%", "Plastic parts will be depreciated at 35%."),
    "E6b": ("40%", "A plastic bumper is depreciated at 40%."),
    "E10": ("48 hours", "The customer is updated at least every 48 hours."),
    "F1": (2500, "The limit is ₹2,500 per claim."),
    "F2": ("no", "No, the add-on wording sets no cap."),
    "F4": ("not_found", "LaneSure's documents hold no such rule."),
    "F5": (None, "You can give the certificate from your DigiLocker account or a certified copy."),
    "F6": (3000, "The limit is ₹3,000 per claim."),
    "F7": (60000, "Up to ₹60,000."),
}


def forms(v):
    if v is None:
        return [None, "yes", "a certified copy", "not_found"]
    if v == "not_found":
        return [v, "Not found", "none", None, "", "N/A", "no rule", "not specified", "unknown"]
    if v == "no":
        return [v, False, "No.", "NO", "No cap", "none", None, "not covered", "0%", "false", "nahi", "unlimited"]
    if isinstance(v, int):
        return [v, str(v), float(v), f"₹{v:,}", f"Rs {v:,}", f"Rs. {v:,}/-", f"up to ₹{v:,}", f"₹{v:,} per claim", f"{v:,} rupees",
                f"INR {v}", None, [v], {"amount": v}]
    n = v.split("%")[0].split()[0]
    if v.endswith("%"):
        return [v, int(n), int(n) / 100, n, f"{n}.0%", f"{n} percent", f"{v} depreciation", f"{v} (Schedule A)", None, "yes", [v]]
    return [v, int(n), f"{n} hrs", f"{n}h", f"{n}-hour", f"within {v}", f"every {v}", f"{v} from the loss", None, "yes", [v], "forty-eight hours"]


class StandIn:
    reply, used = None, False

    def ask(self, messages, usable):
        self.used = True
        text = json.dumps(self.reply)
        return (text if usable(text) else None), {"model": "stand-in", "tries": []}


def main():
    load = lambda f: [json.loads(line) for line in open(f, encoding="utf-8") if line.strip()]
    key = {k["id"]: k["expect"] for k in load("scenarios/key.jsonl")}
    bot, model = A.ASSISTANT, StandIn()
    bot.models = model
    failed, no_ai, checks = [], 0, 0
    for q in load("scenarios/questions.jsonl"):
        def ask(value, answer, cite):
            bot.saved.clear()
            model.used, model.reply = False, {"answer": answer, "value": value, "cite": cite}
            r = bot.ask(q["question"], q["user"], q.get("conversation_id"))
            ok, why = score.check(key[q["id"]], r)
            if not ok:
                failed.append(f"{q['id']}: {why}; short answer {value!r}, cited {cite}; got {r['value']!r}, {r['sources']}")
        if q["id"] not in RIGHT:
            ask(None, "-", [])
            assert not model.used, f"{q['id']} now needs a model: add it to RIGHT"
            no_ai += 1
            continue
        value, answer = RIGHT[q["id"]]
        tries = [(v, answer, [0]) for v in forms(value)]
        tries += [(value, answer, c) for c in [[]] + [[i] for i in range(len(bot.retrieve(q["question"], q["user"]["role"])))]]
        for t in tries:
            ask(*t)
        assert model.used, f"{q['id']} no longer needs a model"
        checks += len(tries)
    print(f"{no_ai} questions answered without AI, {len(RIGHT)} AI questions in {checks} careless forms: {len(failed)} failed")
    print("\n".join(failed[:20]))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
