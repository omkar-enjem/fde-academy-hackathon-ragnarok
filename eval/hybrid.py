"""Today's keyword search against hybrid search (keyword plus meaning) on the same questions. No key needed.
Run: python eval/hybrid.py [--list]   (--list shows the place of the deciding clause for every question)

  original  20 questions of retrieval.jsonl. The way of combining the two lists was chosen on these.
  reworded  40 questions in everyday words, and 8 in Hinglish: retrieval_reworded.jsonl. Written before any run.
  fresh     24 more, and 6 in Hinglish: retrieval_fresh.jsonl. Run once, after everything was fixed.
"In front of the AI" means anywhere in the excerpts (20 at most) that the model reads."""
import json
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(ROOT)
import app as A  # noqa: E402
import meaning  # noqa: E402

GROUPS = {"tune": "original", "reworded": "reworded", "new": "reworded", "hinglish": "Hinglish", "fresh": "fresh", "fresh_hinglish": "Hinglish, fresh"}


def right(want, chunk):
    clause, loc = want["clause"].lower(), chunk["locator"].lower()
    same = loc.endswith(clause) if clause.startswith(("clause ", "section ")) else clause in loc
    return want["file"].lower() in chunk["file"].lower() and same


rows = []
for name in ("retrieval", "retrieval_reworded", "retrieval_fresh"):
    for line in open(f"eval/{name}.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if "accept" not in r:
            r["accept"], r["kind"] = [{"file": r["file"], "clause": r["clause"]}], "tune"
        rows.append(r)

places, times = {}, {}
for mode, model in (("keyword", None), ("hybrid", meaning.Meaning())):
    A.ASSISTANT.meaning = model
    A.ASSISTANT.retrieve("warm up", "claims_executive")
    places[mode], times[mode] = [], []
    for r in rows:
        t = time.perf_counter()
        hits = A.ASSISTANT.retrieve(r["question"], r["role"])
        times[mode].append((time.perf_counter() - t) * 1000)
        places[mode].append(next((n for n, h in enumerate(hits, 1) if any(right(w, h) for w in r["accept"])), None))

if "--list" in sys.argv:
    for r, a, b in zip(rows, places["keyword"], places["hybrid"]):
        print(f"{r['id']:4} {str(a):5} {str(b):5} {r['question']}")
print("\n| questions | n | top 5: keyword | top 5: hybrid | in front of the AI: keyword | in front of the AI: hybrid |\n|---|---|---|---|---|---|")
for g in dict.fromkeys(GROUPS.values()):
    at = [i for i, r in enumerate(rows) if GROUPS[r["kind"]] == g]
    cells = [sum(1 for i in at if places[m][i] and places[m][i] <= top) for top in (5, 99) for m in ("keyword", "hybrid")]
    print(f"| {g} | {len(at)} | " + " | ".join(map(str, cells)) + " |")
print("\nsearch time per question, middle value: " + ", ".join(f"{m} {statistics.median(t):.0f} ms" for m, t in times.items()))
