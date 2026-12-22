"""Label test: a withdrawn circular must not answer today's question. Run: python eval/test_labels.py"""
import datetime as dt
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(ROOT)
import app as A  # noqa: E402

C33, C36, C43 = "Circular_LS-CL-2026-33_scanned.pdf", "Circular_LS-CL-2026-36.pdf", "Circular_LS-CL-2026-43.pdf"

withdrawn = [c for c in A.CHUNKS if c["status"] == "withdrawn" and c["doc_type"] == "circular"]
assert [c["file"] for c in withdrawn] == [C33], withdrawn
c = withdrawn[0]
assert (c["effective_from"], c["effective_to"], c["withdrawn_by"]) == ("2026-09-15", "2026-10-20", C36), c

# Today's question, in different words: the withdrawn circular never reaches the model.
for q in ["Up to what garage estimate can a collision claim be assessed on photographs today?",
          "Is the photo assessment limit still 75,000 rupees?",
          "Photo assessment limit raised: what is the limit until further notice?"]:
    files = [h["file"] for h in A.ASSISTANT.retrieve(q, "claims_executive")]
    assert C33 not in files and C43 in files, (q, files)

# A question about a date on which it applied still finds it.
q = "What was the photo assessment limit for a collision claim on 1 October 2026?"
assert C33 in [h["file"] for h in A.ASSISTANT.retrieve(q, "claims_executive")]

for day, want in [((2026, 10, 1), 75000), ((2026, 10, 20), 50000), ((2026, 11, 1), 50000), ((2026, 12, 18), 60000)]:
    assert A.ASSISTANT.rules.photo_limit(dt.date(*day))[0] == want, (day, want)
# endorsements and the rate card addendum: only what is in effect today reaches the model, unless the question is about the change
ends = {re.search(r"E-\d+", c["locator"]).group(0): c for c in A.CHUNKS if "endorsement E-" in c["locator"]}
assert (ends["E-05"]["status"], ends["E-07"]["status"], ends["E-09"]["status"]) == ("withdrawn", "in_force", "proposed")
seen = lambda q: " ".join(c["file"] + c["locator"] for c in A.ASSISTANT.retrieve(q, "claims_manager"))
towing = seen("What is the towing limit per claim?")
assert "E-05" not in towing and "E-09" not in towing, towing
assert "20_Rate_Card" not in seen("What depreciation applies to plastic parts?")
assert "20_Rate_Card" in seen("What depreciation applies to plastic parts for a policy starting in January 2027?")

print("labels ok")
