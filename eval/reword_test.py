"""Do everyday questions find the right clause when they are put into the documents' words first?

  python eval/reword_test.py            needs GROQ_API_KEY in app/.env. At most 100 short requests to Groq, about 34 on each
                                        of three models; none to Gemini or OpenRouter. About 6 minutes.
  python eval/reword_test.py --no-ai    today's search and the word table only; no key, no requests

Three searches are compared with today's: a table of everyday words (app/words.py), rewording by an AI model, and both.
The AI is asked only when a question has a word that no document prints.

Two sets of questions:
  final        40 written by Claude before the table, but by the same author, who knew them. The table's score is flattering here.
  independent  40 written by an AI model from clauses drawn at random. It has not seen the table, so this is the fair test.
Replies are saved in eval/reword_replies.json as they come. Running it again asks only for what is missing."""
import json
import os
import random
import re
import statistics
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(ROOT)
for stream in (sys.stdout, sys.stderr):     # Windows: the window may not accept every sign
    stream.reconfigure(encoding="utf-8", errors="replace")
import app as A  # noqa: E402
import models  # noqa: E402

SAVED = "eval/reword_replies.json"
GAP = 60 / 6          # seconds between two requests to one model: Groq counts 8,000 tokens a minute
WRITE = ("You write test questions for a motor insurer's claims desk. For each numbered clause write ONE question that this clause answers, the way "
         "an ordinary {who} would say it out loud. Describe the everyday situation. Avoid the clause's own technical words, and do not mention "
         "clause numbers. Keep any city or date that the answer depends on. {lang} Reply with JSON only: a list of {n} strings, in the order of the clauses.")
bot = A.ASSISTANT
lock = threading.Lock()
saved = json.load(open(SAVED, encoding="utf-8")) if os.path.exists(SAVED) else {"questions": {}, "rewordings": {}}


def keep():
    with open(SAVED, "w", encoding="utf-8", newline="\n") as f:
        json.dump(saved, f, ensure_ascii=False, indent=1)


def draw():
    """40 clauses drawn at random (always the same ones), in 8 groups of 5; the last two groups are for Hinglish."""
    kinds = ("wording", "addon_wording", "manual", "sop", "grievance_policy", "circular")
    pool = [c for c in A.CHUNKS if bot.eligible(c, "claims_executive") and c["doc_type"] in kinds and c["version"] in (None, "v5")
            and re.match(r"clause|section [1-9]|paragraph|page", c["locator"]) and 12 <= len(c["text"].split()) <= 160]
    picked = random.Random(2026).sample(pool, 40)
    return [picked[i:i + 5] for i in range(0, 40, 5)]


def in_turns(jobs, rows, what):
    """Run jobs [(key, function(row))], shared out over the models, each model at its own pace. A failed job goes to the next model once."""
    queues = [[j + (0,) for j in jobs[n::len(rows)]] for n in range(len(rows))]
    done = [0]

    def work(n):
        while True:
            with lock:
                if not queues[n]:
                    return
                key, fn, failed = queues[n].pop(0)
            began = time.time()
            try:
                fn(rows[n])
            except Exception as e:
                print(f"  {rows[n][1]}: {type(e).__name__} {getattr(e, 'status_code', '')}")
                if failed == 0:
                    with lock:
                        queues[n if len(rows) == 1 else (n + 1) % len(rows)].append((key, fn, 1))
            done[0] += 1
            print(f"  {what}: {done[0]} requests done")
            time.sleep(max(0, GAP - (time.time() - began)))
    threads = [threading.Thread(target=work, args=(n,)) for n in range(len(rows))]
    [t.start() for t in threads]
    [t.join() for t in threads]


def text_of(row, system, user):
    t = time.perf_counter()
    r = caller.call(*row, [{"role": "system", "content": system}, {"role": "user", "content": user}])
    return (r.choices[0].message.content or "").strip(), round((time.perf_counter() - t) * 1000)


def write_questions(n, group):
    def job(row):
        system = WRITE.format(who="customer or desk worker", n=len(group), lang="Write in Hinglish: Hindi in Latin letters." if n >= 6 else "Write in English.")
        reply, _ = text_of(row, system, "\n\n".join(f"{i}. {c['text'][:700]}" for i, c in enumerate(group, 1)))
        out = json.loads(re.search(r"\[.*\]", reply, re.S).group(0))
        if len(out) != len(group) or not all(isinstance(q, str) and q.strip() for q in out):
            raise ValueError("not one question for each clause")
        with lock:
            saved["questions"][str(n)] = [{"question": q, "file": c["file"], "clause": c["locator"], "by": row[1]} for q, c in zip(out, group)]
            keep()
    return job


def reword(q):
    def job(row):
        reply, ms = text_of(row, bot.REWORD, q)
        if not 0 < len(reply.split()) <= 60:
            raise ValueError("unusable reply")
        with lock:
            saved["rewordings"][q] = {"to": " ".join(reply.split()), "ms": ms, "by": row[1]}
            keep()
    return job


def right(want, chunk):
    clause, loc = want["clause"].lower(), chunk["locator"].lower()
    same = loc.endswith(clause) if clause.startswith(("clause ", "section ")) else clause in loc
    name = re.sub(r"^\d+_|_v\d\.pdf$", "", want["file"]).lower()      # the same clause in another version of the wording counts too
    return name in chunk["file"].lower() and same


def main():
    ai = "--no-ai" not in sys.argv
    groups = draw()
    if ai:
        rows = [m for m in models.chain() if m[0] not in (models.GEMINI, models.OPENROUTER)]
        if not rows:
            raise SystemExit("No Groq key found. Add GROQ_API_KEY to app/.env, or use --no-ai.")
        jobs = [(n, write_questions(n, g)) for n, g in enumerate(groups) if str(n) not in saved["questions"]]
        in_turns(jobs, rows, "writing questions")
    final = [json.loads(line) for line in open("eval/retrieval_final.jsonl", encoding="utf-8")]
    tests = [("final" + (", Hinglish" if "hinglish" in r["kind"] else ", English"), r["question"], r["role"], r["accept"]) for r in final]
    for n, qs in sorted(saved["questions"].items()):
        tests += [("independent, " + ("Hinglish" if int(n) >= 6 else "English"), q["question"], "claims_executive", [q]) for q in qs]
    weak = [t[1] for t in tests if bot.is_weak(t[1])]
    if ai:
        in_turns([(q, reword(q)) for q in dict.fromkeys(weak) if q not in saved["rewordings"]], rows, "rewording")

    ways = [("today", set(), False), ("word table", {"words"}, False)] + ([("AI", set(), True), ("both", {"words"}, True)] if saved["rewordings"] else [])
    place = {}
    for name, search, use in ways:
        bot.search = search
        place[name] = [next((n for n, h in enumerate(bot.retrieve(q, role, reworded=saved["rewordings"].get(q, {}).get("to") if use else None), 1)
                             if any(right(w, h) for w in accept)), 99) for _, q, role, accept in tests]
    for title, top in (("Deciding clause in the top 5", 5), ("Deciding clause anywhere in what the AI reads", 98)):
        print(f"\n{title}\n| questions | n | " + " | ".join(w[0] for w in ways) + " |\n|---|---|" + "---|" * len(ways))
        for g in dict.fromkeys(t[0] for t in tests):
            at = [i for i, t in enumerate(tests) if t[0] == g]
            print(f"| {g} | {len(at)} | " + " | ".join(str(sum(place[w[0]][i] <= top for i in at)) for w in ways) + " |")
    ms = [r["ms"] for r in saved["rewordings"].values()]
    print(f"\n{len(set(weak))} of {len(tests)} questions have a word that no document prints, so only these are reworded.")
    if ms:
        print(f"Time added by one rewording: middle {statistics.median(ms) / 1000:.1f} s, slowest {max(ms) / 1000:.1f} s. {len(ms)} of {len(set(weak))} came back.")


caller = models.Models()
if __name__ == "__main__":
    main()
