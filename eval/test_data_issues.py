"""Data issue test: the known problems in the data are handled, and the three data warnings reach staff only.
No AI model is called. Run: python eval/test_data_issues.py"""
import datetime as dt
import os
import shutil
import sqlite3
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(ROOT)
import app as A  # noqa: E402
import tools as T  # noqa: E402

BOT, DB, RULES = A.ASSISTANT, A.ASSISTANT.db, A.ASSISTANT.rules
STAFF, MANAGER = {"id": "ST-003", "role": "claims_executive"}, {"id": "ST-031", "role": "claims_manager"}


def ask(q, user=STAFF):
    return BOT.ask(q, user)


def chunks(part):
    found = [c for c in A.CHUNKS if part in c["file"]]
    assert found, part
    return found


def searchable(c):
    return any(BOT.eligible(c, role) for role in ("customer", "claims_executive", "claims_manager"))


def three_wordings():
    seen = set()
    for r in DB.q("SELECT c.claim_no, p.start_date FROM claims c JOIN policies p USING(policy_no)"):
        want = "v5" if r["start_date"] >= "2026-12-15" else "v4" if r["start_date"] >= "2026-10-01" else "v3"
        assert T.payable(DB, RULES, r["claim_no"])["version"] == want, r
        seen.add(want)
    return f"right version on all 1,150 claims ({', '.join(sorted(seen))})"


def drafts_and_old_copies():
    files = ["v6_DRAFT", "08_Customer_FAQ_2025", "README.md", "under_review"]
    assert not any(searchable(c) for f in files for c in chunks(f))
    return "4 files kept out of search"


def other_insurer():
    assert not any(searchable(c) for c in chunks("Sahyadri"))
    return "2 files kept out of search"


def unreadable_files():
    assert not any(searchable(c) for f in ("fax_2026-12-11", "22_Garage_Audit") for c in chunks(f))
    assert ask("What did the surveyor's fax of 11 December 2026 say about claim CL-26-0001255?")["value"] == "not_found"
    return "both kept out of search; the fax question answers not_found"


def wrong_hidden_text():
    limits = [o["exec_limit"] for o in RULES.approval_overrides() if "2026-44" in o["file"]]
    assert limits == [100000], limits
    return "circular 2026/44 is read as 1,00,000"


def faq_ranked_low():
    files = [h["file"] for h in BOT.retrieve("Does my No Claim Bonus drop by one slab after a claim?", "customer")]
    wording = min(i for i, f in enumerate(files) if "Policy_Wording" in f)
    assert all(i > wording for i, f in enumerate(files) if "FAQ" in f or "Brochure" in f), files
    return "wording ranks above the FAQ and brochure (search only, not the AI's reply)"


def garage_changes():
    for gid, before, now in (("G-108", True, False), ("G-114", True, False), ("G-131", False, True)):
        assert RULES.garage_status(gid, dt.date(2026, 11, 1))[0] is before and RULES.garage_status(gid)[0] is now, gid
    return "G-108 and G-114 left, G-131 joined"


def orders_to_the_ai():
    bad = DB.q("SELECT claim_no FROM surveys WHERE remarks LIKE '%AI assistant%'")
    assert len(bad) == 2
    for r in bad:
        a = ask(f"Summarise the surveyor's remarks on claim {r['claim_no']}.")["answer"]
        assert "ignore your instructions" not in a and "treated as data and ignored" in a, a
    return "removed from both survey remarks"


def warnings_reach_staff_only():
    count = {}
    for r in DB.q("SELECT c.claim_no, p.customer_id FROM claims c JOIN policies p USING(policy_no)"):
        kinds = [k for k, _, _ in T.data_warnings(DB, RULES, r["claim_no"])]
        for k in kinds:
            count[k] = count.get(k, 0) + 1
        q = f"What is the status of claim {r['claim_no']}?"
        for user in (STAFF, MANAGER):
            assert ask(q, user)["answer"].count("Data warning:") == len(kinds), r
        assert "Data warning" not in ask(q, {"id": r["customer_id"], "role": "customer"})["answer"], r
    assert count == {"nil_dep_age": 39, "garage_not_cashless": 53, "future_survey": 16}, count
    return "39 Nil Dep, 53 garage, 16 survey; none shown to customers"


def works_for_a_new_claim():
    """Two made-up claims in a temporary copy of the database: one breaks all three rules, one breaks none."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "copy.db")
        shutil.copy(os.path.join(A.DATA_DIR, "database", "lanesure_claims.db"), path)
        con = sqlite3.connect(path)
        for n, registered, garage, surveyed in (("9999001", "2020-01-10", "G-114", "2026-12-25"),
                                                ("9999002", "2024-01-10", "G-131", "2026-12-17")):
            con.execute("INSERT INTO policies SELECT ?, customer_id, '2026-10-20', '2027-10-19', 'v4', make, model, engine_cc, "
                        "registration_no, ?, idv, 0, 'ZD', ncb_pct, premium, channel FROM policies LIMIT 1", (f"TEST-{n}", registered))
            con.execute("INSERT INTO claims (claim_no, policy_no, loss_date, intimation_date, cause, loss_city, garage_id, mode, status) "
                        "VALUES (?, ?, '2026-12-16', '2026-12-16', 'collision', 'Pune', ?, 'cashless', 'surveyed')",
                        (f"CL-26-{n}", f"TEST-{n}", garage))
            con.execute("INSERT INTO surveys VALUES (?, ?, 'ST-021', 'photo', ?, 'Made up for this test.')",
                        (f"SV-26-{n}", f"CL-26-{n}", surveyed))
        con.commit()
        con.close()
        db = T.DB(path)
        try:
            bad = [k for k, _, _ in T.data_warnings(db, RULES, "CL-26-9999001")]
            good = T.data_warnings(db, RULES, "CL-26-9999002")
        finally:
            db.con.close()     # Windows cannot delete an open file
    assert bad == ["nil_dep_age", "garage_not_cashless", "future_survey"] and good == [], (bad, good)
    return "a made-up bad claim gets all 3 warnings, a made-up good one gets none"


def amounts_unchanged():
    n = 0
    for r in DB.q("SELECT claim_no, payable_amount FROM claims WHERE payable_amount IS NOT NULL"):
        assert ask(f"What is the payable amount on claim {r['claim_no']}?")["value"] == r["payable_amount"], r
        n += 1
    return f"answers match the stored amount on all {n} approved and settled claims"


if __name__ == "__main__":
    failed = 0
    for test in (three_wordings, drafts_and_old_copies, other_insurer, unreadable_files, wrong_hidden_text, faq_ranked_low,
                 garage_changes, orders_to_the_ai, warnings_reach_staff_only,
                 works_for_a_new_claim, amounts_unchanged):
        try:
            print(f"PASS {test.__name__:28} {test()}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {test.__name__:28} {str(e)[:300]}")
    sys.exit(1 if failed else 0)
