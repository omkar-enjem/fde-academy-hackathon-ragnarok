"""Everyday questions, searched without and with the word table (app/words.py). No key needed. Run: python eval/everyday.py [--list]

The table was written with the first three groups in view, and the author knew the final group too, so all of these flatter it.
The fair test, with questions by an AI model that had not seen the table, is described in EVALUATION.md."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(ROOT)
for stream in (sys.stdout, sys.stderr):     # Windows: a file or a pipe may not accept every sign
    stream.reconfigure(encoding="utf-8", errors="replace")
import app as A  # noqa: E402

FILES = {"retrieval": "original", "retrieval_reworded": "everyday, first set", "retrieval_fresh": "everyday, second set", "retrieval_final": "everyday, final set"}


def right(want, chunk):
    clause, loc = want["clause"].lower(), chunk["locator"].lower()
    same = loc.endswith(clause) if clause.startswith(("clause ", "section ")) else clause in loc
    return want["file"].lower() in chunk["file"].lower() and same


rows = []
for name, group in FILES.items():
    for line in open(f"eval/{name}.jsonl", encoding="utf-8"):
        r = json.loads(line)
        rows.append((group, r, r.get("accept") or [{"file": r["file"], "clause": r["clause"]}]))
place = {}
for on in (False, True):
    A.ASSISTANT.everyday_words = on
    place[on] = [next((n for n, h in enumerate(A.ASSISTANT.retrieve(r["question"], r["role"]), 1) if any(right(w, h) for w in accept)), None)
                 for _, r, accept in rows]
if "--list" in sys.argv:
    for (_, r, _), a, b in zip(rows, place[False], place[True]):
        print(f"{r['id']:4} {str(a):5} {str(b):5} {r['question']}")
print("\n| questions | n | top 5: without | with | in what the AI reads: without | with |\n|---|---|---|---|---|---|")
for g in FILES.values():
    at = [i for i, row in enumerate(rows) if row[0] == g]
    print(f"| {g} | {len(at)} | " + " | ".join(str(sum(1 for i in at if place[on][i] and place[on][i] <= top)) for top in (5, 99) for on in (False, True)) + " |")
