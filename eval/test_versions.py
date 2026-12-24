"""The policy start date picks the wording. Run: python eval/test_versions.py. No AI key is needed.

For every rule that changed between wording versions 3, 4 and 5, in several phrasings and with start dates written in many ways, this checks that
the right clause is near the top of what the AI model reads, that no other version of the wording is there, that a reply with another
version's figure is passed over, and that the answer names the wording. The two boundary days of each version are among the dates.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(ROOT)
import app as A  # noqa: E402

BOT = A.ASSISTANT
STAFF = {"id": "ST-003", "role": "claims_executive"}
DATES = {"v3": ["1 April 2025", "1 June 2025", "1 September 2025", "1st August 2026", "Aug 2026", "June 1, 2026", "01/06/2026", "15-08-2026", "2026-08-01", "30 September 2026"],
         "v4": ["1 October 2026", "10 Oct 2026", "20/11/2026", "November 2026", "14 December 2026"],
         "v5": ["15 December 2026", "16 Dec 2026", "17/12/2026"]}
START = ["A customer's policy started on {d}. ", "My policy began {d}. ", "The policy was bought in {d}. ", "Policy start date {d}: ", "For a policy that commenced on {d}, "]
RULES = {   # clause -> phrasings, {version: (right, a wrong version's answer)}
    "clause F1": (["How soon after a loss must they intimate an own-damage claim?", "How many days do I have to report an accident?", "What is the deadline to report a claim?",
                   "by when should I tell you about the crash?"], {"v3": ("7 days", "48 hours"), "v4": ("48 hours", "7 days"), "v5": ("48 hours", "7 days")}),
    "Schedule A": (["What is the depreciation rate on plastic parts?", "How much is deducted for a plastic bumper?", "What depreciation applies to rubber parts?"],
                   {"v3": ("50%", None), "v4": ("40%", None), "v5": ("40%", None)}),
    "Schedule B": (["What is the compulsory deductible for a 1,200 cc car?", "What compulsory deductible applies to an engine above 1,500 cc?"],
                   {"v3": (1000, 1500), "v4": (1500, 1000), "v5": (1500, 1000)}),
    "clause C4A": (["The policy has the Consumables add-on. The garage used consumables worth Rs 8,000 on one claim. How much of that will LaneSure pay?",
                    "What is the most paid for consumables under the Consumables add-on?"], {"v3": (8000, 5000), "v4": (8000, 5000), "v5": (5000, None)}),
}


class StandIn:
    """Gives the wrong version's answer first, then the right one."""

    def __init__(self, right, wrong):
        self.right, self.wrong, self.passed_over = right, wrong, None

    def ask(self, messages, usable):
        say = lambda v: json.dumps({"answer": f"It is {v}.", "value": v, "cite": [0]})
        self.passed_over = self.wrong is None or not usable(say(self.wrong))
        assert usable(say(self.right)), "the right answer was passed over"
        return say(self.right), {"model": "stand-in", "tries": []}


bad, n = [], 0
for loc, (phrasings, answers) in RULES.items():
    for v, dates in DATES.items():
        for i, d in enumerate(dates):
            for j, p in enumerate(phrasings):
                q = START[(i + j) % len(START)].format(d=d) + p
                hits = BOT.retrieve(q, "claims_executive", user=STAFF)
                got = [c["version"] for c in hits if c["doc_type"] == "wording"]
                place = next((k for k, c in enumerate(hits) if c["locator"] == loc and c["version"] == v), None)
                BOT.models, BOT.saved = StandIn(*answers[v]), {}
                r = BOT.ask(q, STAFF)
                n += 1
                wrong = [w for w, x in (("another version is shown", set(got) - {v}), ("the clause is missing or low", place is None or place > 7), ("a wrong figure was accepted", not BOT.models.passed_over),
                                        ("the wrong value", r["value"] != answers[v][0]), ("the wording is not named", f"Wording {v} applies" not in r["answer"]),
                                        ("the clause is not cited", not any(f"_v{v[1]}.pdf, {loc}" in s for s in r["sources"]))) if x]
                if wrong:
                    bad.append((wrong, place, q))
print(f"{n - len(bad)} of {n} dated questions passed")
for b in bad[:25]:
    print("  FAIL", *b)

# no start date: the newest wording answers, and the answer says what an older policy gets
for q, right, older in [("How soon must an own-damage claim be reported?", "48 hours", "7 days"), ("What is the depreciation rate on plastic parts?", "40%", "50%")]:
    BOT.models, BOT.saved = StandIn(right, None), {}
    r = BOT.ask(q, STAFF)
    print(r["answer"])
    ok = older in r["answer"] and "1 April 2025" in r["answer"]
    bad += [] if ok else [q]
# a customer who gives no date gets the wording of their own policy
BOT.models, BOT.saved = StandIn("7 days", "48 hours"), {}
r = BOT.ask("How soon must I report an accident?", {"id": "CU-10967", "role": "customer"})
print(r["answer"])
bad += [] if "Wording v3 applies" in r["answer"] and BOT.models.passed_over else ["customer without a date"]
r = BOT.ask("A policy started on 1 March 2025. How soon must a claim be reported?", STAFF)
bad += [] if r["value"] == "not_found" else ["older than every wording"]
print("all passed" if not bad else f"{len(bad)} failed")
sys.exit(bool(bad))
