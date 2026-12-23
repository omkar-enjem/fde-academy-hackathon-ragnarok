"""Everyday wordings and small typos of count questions, for an executive, a manager and a customer. No AI model is called.
Each line of count_wordings.jsonl says what must come back: a [status, city] count, "no_number" (the assistant says what it cannot
do), or "rules" (a question about a rule, which must still go to the document search). The "held-out" lines were written before the
code they test. Run: python eval/test_count_wordings.py [fix|held-out]"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(ROOT)
import app as A  # noqa: E402

BOT, DB = A.ASSISTANT, A.ASSISTANT.db
USERS = [{"id": "ST-003", "role": "claims_executive"}, {"id": "ST-031", "role": "claims_manager"}, {"id": "CU-11738", "role": "customer"}]


def expected(want, user):
    status, city = want
    sql, args = "SELECT COUNT(*) AS n FROM claims JOIN policies USING(policy_no) WHERE 1=1", []
    for column, value in (("status", status), ("loss_city", city), ("customer_id", user["id"] if user["role"] == "customer" else None)):
        if value:
            sql += f" AND {column}=?"; args.append(value)
    return DB.q(sql, tuple(args))[0]["n"]


searched = []
search = BOT.rag
BOT.rag = lambda s: searched.append(1) or {"result": BOT.out("(document search)")}
BOT.graph = BOT._build()

only, total, failed = sys.argv[1:], {}, 0
for line in open("eval/count_wordings.jsonl", encoding="utf-8"):
    row = json.loads(line)
    if only and row["set"] not in only:
        continue
    for user in USERS:
        searched.clear()
        r = BOT.ask(row["question"], user)
        got = "rules" if searched else "refused" if r["refused"] else "no_number" if r["value"] is None else r["value"]
        want = expected(row["want"], user) if isinstance(row["want"], list) else row["want"]
        done = total.setdefault(row["set"], [0, 0])
        done[0] += got == want; done[1] += 1
        if got != want:
            failed += 1
            print(f"FAIL {row['set']:9}{user['role']:17}{row['question']}  ->  {got} (expected {want}): {r['answer'][:110]}")
for name, (ok, n) in total.items():
    print(f"{name}: {ok} of {n} passed")
sys.exit(1 if failed else 0)
