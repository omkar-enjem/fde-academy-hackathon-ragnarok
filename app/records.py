"""Plain facts from one claim's or one policy's own record: dates, garage, car, add-ons, reasons. No AI model is used.

Each fact has a pattern for the question and a function that writes the answer. The caller has already checked whose record it is.
Amounts, approvers, deadlines and surveys have their own rules in agent.py; this file only reads what is stored."""
import datetime as dt
import re

import tools as T

ADDONS = {"ZD": "Nil Depreciation", "CON": "Consumables", "EP": "Engine Protect"}
ASKED = {"ZD": r"\b(?:nil|zero)[ -]?dep\w*", "CON": r"\bconsumables?\b", "EP": r"\bengine protect\w*"}


def day(iso):
    return T.fmt_date(dt.date.fromisoformat(iso))


def addon_names(p):
    return [ADDONS.get(a.strip(), a.strip()) for a in (p["addons"] or "").split(",") if a.strip()]


# ---------- one claim: (name, pattern, function(db, claim, question) -> (answer, value, tables)) ----------

def why_rejected(db, c, q):
    if c["status"] != "rejected":
        return f"Claim {c['claim_no']} was not rejected: its status is {c['status']}.", c["status"], "claims"
    return f"Claim {c['claim_no']} was rejected. The reason on record is: {c['rejection_reason'] or 'none given'}.", c["rejection_reason"] or "not_found", "claims"


def paid(db, c, q):
    y = db.payments(c["claim_no"])
    if not y:
        return f"No payment is recorded on claim {c['claim_no']}. Its status is {c['status']}.", "not_found", "payments, claims"
    y = y[0]
    return f"{T.inr(y['amount'])} was paid on claim {c['claim_no']} on {day(y['paid_on'])}, to the {y['paid_to']}.", day(y["paid_on"]), "payments"


def garage(db, c, q):
    g = db.garage(c["garage_id"])
    name = f"{c['garage_id']}, {g['name']} ({g['city']})" if g else c["garage_id"]
    return f"Claim {c['claim_no']} is with garage {name}. The repair is settled as {c['mode']}.", c["garage_id"], "claims, garages"


def survey(db, c, q):
    s = db.survey(c["claim_no"])
    if not s:
        return f"No survey is recorded yet on claim {c['claim_no']}. Its status is {c['status']}.", "not_found" if "when" in q or "date" in q else "no", "surveys, claims"
    s = s[0]
    ahead = dt.date.fromisoformat(s["survey_date"]) > T.TODAY
    return (f"The survey on claim {c['claim_no']} is a {s['survey_type']} survey dated {day(s['survey_date'])}.",
            day(s["survey_date"]) if "when" in q or "date" in q else "no" if ahead else "yes", "surveys")


def parts(db, c, q):
    items = db.items(c["claim_no"])
    if not items:
        return f"No parts are recorded yet on claim {c['claim_no']}.", "not_found", "claim_items"
    return (f"Parts and materials recorded on claim {c['claim_no']}: "
            + "; ".join(f"{i['part_name']} ({i['material']}, part {T.inr(i['part_cost'])}, labour {T.inr(i['labour_cost'])})" for i in items) + ".", None, "claim_items")


CLAIM = [
    ("why_rejected", r"\b(?:why|reason)\b.*\b(?:reject\w*|declin\w*|denied|refused)\b|\brejection reason\b", why_rejected),
    ("paid", r"\bwhen\b.*\b(?:paid|settled|payment|money)\b|\b(?:date|day)\b.*\b(?:paid|payment|settled|settlement)\b|\bpayment date\b", paid),
    ("loss", r"(?<!what time )\b(?:when|date|day)\b(?!.*\b(?:days|late|on time)\b).*\b(?:loss|accident|crash|happen\w*|occur\w*)\b", lambda db, c, q: (
        f"The loss on claim {c['claim_no']} was on {day(c['loss_date'])} in {c['loss_city']}.", day(c["loss_date"]), "claims")),
    ("reported", r"\b(?:when|date)\b(?!.*\bon time\b).*\b(?:reported|intimated|intimation|registered)\b", lambda db, c, q: (
        f"Claim {c['claim_no']} was reported on {day(c['intimation_date'])}. The loss was on {day(c['loss_date'])}.", day(c["intimation_date"]), "claims")),
    ("cause", r"\bcause\b|\bwhat (?:kind|type) of (?:loss|claim|accident)\b", lambda db, c, q: (
        f"The cause recorded on claim {c['claim_no']} is {c['cause'].replace('_', ' ')}, in {c['loss_city']}.", c["cause"].replace("_", " "), "claims")),
    ("city", r"\bwhere (?:did|was)\b.*\b(?:loss|accident|happen\w*|crash)\b|\b(?:which|what) city\b", lambda db, c, q: (
        f"The loss on claim {c['claim_no']} happened in {c['loss_city']}.", c["loss_city"], "claims")),
    ("mode", r"\b(?:cashless|reimbursement)\b", lambda db, c, q: (
        f"Claim {c['claim_no']} is a {c['mode']} claim.", c["mode"], "claims")),
    ("garage", r"\b(?:which|what|whose|name of (?:the )?)\b ?(?:garage|workshop)\b|\bwhere is\b.*\b(?:car|vehicle)\b", garage),
    ("estimate", r"\b(?:garage |repair )?estimate\b(?!.*\bsurvey)", lambda db, c, q: (
        f"The garage estimate on claim {c['claim_no']} is {T.inr(c['estimate_amount'])}. It is not the payable amount.", c["estimate_amount"], "claims")),
    ("survey", r"\bwhen\b.*\bsurvey\w*|\bsurvey date\b|\bdate of (?:the )?survey\b|\b(?:has|was|is)\b.*\bsurvey\w* (?:been )?(?:done|completed|over|finished)\b|\bbeen surveyed\b", survey),
    ("parts", r"\b(?:which|what|list|show)\b.*\bparts\b", parts),
]

# ---------- one policy: function(policy, wording version) -> (answer, value) ----------

POLICY = [
    ("addon", "|".join(rf"^(?:do i|have i|does|has)\b[^,.;]{{0,45}}\b(?:have|got|include|carry|with)\b[^,.;]{{0,20}}{p}[\w -]{{0,30}}\??$"
                       rf"|^is\b[^,.;]{{0,8}}{p}[\w -]{{0,12}} (?:on|in|under|part of) (?:my|this|the)? ?(?:policy|claim|car)\b[\w -]*\??$" for p in ASKED.values()), None),
    ("addons", r"\b(?:which|what|any|list)\b.*\badd-?\s?ons?\b", lambda p, v: (
        f"has {', '.join(addon_names(p))}" if addon_names(p) else "has no add-ons", ", ".join(addon_names(p)) or "none")),
    ("wording", r"\b(?:which|what)\b.*\b(?:wording|version)\b.*\b(?:govern\w*|appl\w*|my|policy|claim|under|cover\w*)\b", lambda p, v: (
        f"started on {day(p['start_date'])}, so wording {v} governs it for the whole policy year (clause A2)", v)),
    ("end", r"\b(?:expir\w*|end date|valid (?:until|till|up to))\b|\bwhen\b.*\bpolicy\b.*\bend\w*\b", lambda p, v: (f"ends on {day(p['end_date'])}", day(p["end_date"]))),
    ("start", r"\bstart date\b|\bwhen\b.*\bpolicy\b.*\b(?:start\w*|begin|began|commenc\w*)\b", lambda p, v: (f"started on {day(p['start_date'])}", day(p["start_date"]))),
    ("idv", r"\bidv\b|\binsured (?:declared )?value\b", lambda p, v: (f"has an IDV of {T.inr(p['idv'])}", p["idv"])),
    ("voluntary", r"\bvoluntary (?:deductible|excess)\b", lambda p, v: (f"has a voluntary deductible of {T.inr(p['voluntary_deductible'] or 0)}", p["voluntary_deductible"] or 0)),
    ("compulsory", r"\bcompulsory (?:deductible|excess)\b(?!.*\bcc\b)", None),      # needs the wording: agent.t_policy_fact
    ("premium", r"\bpremium\b", lambda p, v: (f"has a premium of {T.inr(p['premium'])}", p["premium"])),
    ("car", r"\b(?:which|what) (?:car|vehicle|make|model)\b|\bregistration (?:number|no)\b|\bengine (?:capacity|size|cc)\b", lambda p, v: (
        f"covers a {p['make']} {p['model']}, {p['engine_cc']:,} cc, registration {p['registration_no']}, first registered on {day(p['registration_date'])}",
        f"{p['make']} {p['model']}")),
    ("number", r"\bpolicy (?:number|no)\b", lambda p, v: ("is the policy on record", p["policy_no"])),
]


def claim_fact(q):
    return next((n for n, pat, _ in CLAIM if re.search(pat, q)), None)


def policy_fact(q):
    return next((n for n, pat, _ in POLICY if re.search(pat, q)), None)


def answer_claim(db, claim, name, q):
    return next(f for n, _, f in CLAIM if n == name)(db, claim, q)


def answer_policy(policy, version, name, q):
    if name == "addon":
        code = next(a for a, p in ASKED.items() if re.search(p, q))
        has = ADDONS[code] in addon_names(policy)
        return f"{'has' if has else 'does not have'} the {ADDONS[code]} add-on", "yes" if has else "no"
    text, value = next(f for n, _, f in POLICY if n == name)(policy, version)
    if name == "car" and "registration" in q:
        value = policy["registration_no"]
    if name == "car" and "engine" in q:
        value = f"{policy['engine_cc']} cc"
    return text, value
