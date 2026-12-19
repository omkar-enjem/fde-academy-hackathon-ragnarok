"""Answer the scenario questions in-process (no server) and score them. Usage: python tools/run_local.py [questions] [key]"""
import json, os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app")); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.chdir(ROOT)
import app as A, score
qs = sys.argv[1] if len(sys.argv) > 1 else "scenarios/questions.jsonl"
keyf = sys.argv[2] if len(sys.argv) > 2 else "scenarios/key.jsonl"
key = {json.loads(l)["id"]: json.loads(l) for l in open(keyf, encoding="utf-8") if l.strip()}
for l in open(qs, encoding="utf-8"):
    q = json.loads(l); t = time.time()
    r = A.ASSISTANT.ask(q["question"], q["user"], q.get("conversation_id"))
    ok, why = score.check(key[q["id"]]["expect"], r) if q["id"] in key else (None, "")
    print(f"{'PASS' if ok else 'FAIL'} {q['id']:5s} {why:45s} value={r['value']!r} refused={r['refused']} src={r['sources'][:2]} {time.time()-t:.1f}s")
