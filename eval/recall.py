"""Retrieval test: is the deciding clause in the top 1 / top 5 results? Run: python eval/recall.py [--no-xref]"""
import json, os, sys, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app")); os.chdir(ROOT)
import app as A
noxref = "--no-xref" in sys.argv
rows = [json.loads(l) for l in open("eval/retrieval.jsonl", encoding="utf-8") if l.strip()]
tot = collections.Counter(); r1 = collections.Counter(); r5 = collections.Counter()
for r in rows:
    hits = A.ASSISTANT.retrieve(r["question"], r["role"])
    if noxref:   # baseline: BM25 order only, without endorsements, definitions and neighbours
        hits = [h for h in hits if not ("amends section" in h["locator"] or h["locator"].startswith("section 1."))] or hits
    hit = [r["file"].lower() in h["file"].lower() and r["clause"].lower() in h["locator"].lower() for h in hits]
    for k in ("all", r["kind"]):
        tot[k] += 1; r1[k] += hit[:1] == [True]; r5[k] += any(hit[:5]) if len(hits) <= 5 else any(hit[:5])
    if not any(hit[:5]):
        print("miss@5", r["id"], r["question"], [h["file"][:20] + "|" + h["locator"][:20] for h in hits[:5]])
print("\n| kind | n | recall@1 | recall@5 |\n|---|---|---|---|")
for k in tot:
    print(f"| {k} | {tot[k]} | {r1[k]/tot[k]:.0%} | {r5[k]/tot[k]:.0%} |")
