"""Which model answered each question, how long it took, and what it used. Reads app/logs/answers.jsonl.

Usage: python tools/ai_report.py            every question asked today
       python tools/ai_report.py --last 53  only the last 53 questions (one full scenario run)
"""
import argparse
import datetime as dt
import json
import os
import statistics
import sys

LOG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "logs", "answers.jsonl")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")     # Windows: a file or a pipe may not accept the rupee sign
    p = argparse.ArgumentParser()
    p.add_argument("--last", type=int)
    p.add_argument("--log", default=LOG)
    a = p.parse_args()
    if not os.path.exists(a.log):
        raise SystemExit("No questions recorded yet. Start the assistant, ask something, then run this again.")
    rows = [json.loads(line) for line in open(a.log, encoding="utf-8") if line.strip()]
    rows = rows[-a.last:] if a.last else [r for r in rows if r["at"][:10] == dt.date.today().isoformat()]

    print("| Answered by | Questions | Middle time | Slowest |\n|---|---|---|---|")
    for kind in dict.fromkeys(r["answered_by"] for r in rows):
        ms = [r["ms"] for r in rows if r["answered_by"] == kind]
        print(f"| {kind} | {len(ms)} | {statistics.median(ms) / 1000:.2f} s | {max(ms) / 1000:.2f} s |")

    ai = [r for r in rows if r["tries"]]
    if not ai:
        return
    print("\n| Question | Model that answered | Time | Tries | Tokens in / out | Cost |\n|---|---|---|---|---|---|")
    for r in ai:
        known = [t for t in r["tries"] if t["tokens_in"] is not None]
        tokens = f"{sum(t['tokens_in'] for t in known)} / {sum(t['tokens_out'] for t in known)}" if known else "not reported"
        costs = [t["cost"] for t in known if t["cost"] is not None]
        cost = f"${sum(costs):.4f}" if costs else "not reported"
        print(f"| {r['question'][:60]} | {r['model'] or 'none'} | {r['ms'] / 1000:.1f} s | {len(r['tries'])} | {tokens} | {cost} |")
    print("\n| Model | Tries | Usable replies | Other results |\n|---|---|---|---|")
    tries = [t for r in ai for t in r["tries"]]
    for m in dict.fromkeys(t["model"] for t in tries):
        res = [t["result"] for t in tries if t["model"] == m]
        other = {x: res.count(x) for x in res if x != "ok"}
        print(f"| {m} | {len(res)} | {res.count('ok')} | {', '.join(f'{k}: {v}' for k, v in other.items()) or '-'} |")
    print("\nA try marked 'still running' was slower than the model that answered, so its tokens are not known.")


if __name__ == "__main__":
    main()
