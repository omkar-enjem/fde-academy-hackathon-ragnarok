"""Count test: reworded questions, dates and roles. Expected numbers come from separate SQL. No AI model is called.
Run: python eval/test_counts.py"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(ROOT)
import app as A  # noqa: E402

BOT, DB = A.ASSISTANT, A.ASSISTANT.db
STAFF, CUSTOMER = {"id": "ST-003", "role": "claims_executive"}, {"id": "CU-11738", "role": "customer"}


def sql(q):
    return DB.q("SELECT COUNT(*) AS n FROM " + q)[0]["n"]


PUNE = sql("claims WHERE status='settled' AND loss_city='Pune'")
CASES = [
    # the same question in different words
    *[(STAFF, q, PUNE) for q in ("How many claims from Pune have been settled so far?", "Give me the number of settled claims in Pune.",
                                 "Count the claims settled in Pune, please", "Pune mein kitne claims settle hue hain?")],
    (STAFF, "How many claims are waiting for a claims manager today?", sql("claims WHERE status='referred'")),
    # dates
    (STAFF, "How many claims were settled on 17 December 2026?", sql("payments WHERE paid_on='2026-12-17'")),
    (STAFF, "How many claims were settled on 17/12/2026?", sql("payments WHERE paid_on='2026-12-17'")),
    (STAFF, "How many claims were settled in December 2026?", sql("payments WHERE paid_on LIKE '2026-12-%'")),
    (STAFF, "How many claims were settled between 1 November 2026 and 30 November 2026?", sql("payments WHERE paid_on LIKE '2026-11-%'")),
    (STAFF, "How many claims were approved in December 2026?", sql("claims WHERE status='approved' AND last_updated LIKE '2026-12-%'")),
    (STAFF, "How many claims were reported in November 2026?", sql("claims WHERE intimation_date LIKE '2026-11-%'")),
    (STAFF, "How many claims were settled on 22 December 2026?", "not_found"),
    # a condition it cannot apply gets no number
    *[(STAFF, q, None) for q in ("How many claims have not been settled?", "How many flood claims were settled in Pune?",
                                 "How many claims from Nagpur have been settled?", "How many claims were settled last week?")],
    # a customer is counted on their own policies only
    (CUSTOMER, "How many claims have been settled?",
     sql("claims JOIN policies USING(policy_no) WHERE status='settled' AND customer_id='CU-11738'")),
    (CUSTOMER, "How many claims from Pune have been settled so far?",
     sql("claims JOIN policies USING(policy_no) WHERE status='settled' AND loss_city='Pune' AND customer_id='CU-11738'")),
]
# questions about a rule still go to the document search
RULES = ["How many claims can I make in a policy year under Nil Depreciation?", "How many days do I have to report a claim?"]

failed = 0
for user, q, want in CASES:
    got = BOT.ask(q, user)["value"]
    failed += got != want
    print(f"{'PASS' if got == want else 'FAIL'} {user['role']:16} {q}  ->  {got}" + ("" if got == want else f" (expected {want})"))
for q in RULES:
    got = BOT.route({"question": q, "user": STAFF})["intent"]
    failed += got != "rag"
    print(f"{'PASS' if got == 'rag' else 'FAIL'} {'route':16} {q}  ->  {got}")
sys.exit(1 if failed else 0)
