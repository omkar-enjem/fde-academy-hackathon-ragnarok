"""Reads a "how many claims" question: which status, city and dates it asks for. No AI model is used.

Small typos and other spellings are corrected first (`tidy`), and `kind` decides whether the question is about claim records at all.
Every word that is not understood is returned in `unknown`, so the assistant can say what it cannot count by
instead of leaving that condition out."""
import calendar
import datetime as dt
import re

from tools import MONTHS, TODAY, fmt_date

COUNT_RE = re.compile(r"\bhow many (?!days|hours|weeks|months|years|times|working)(?:[\w-]+ ){0,3}claims\b"
                      r"|\b(?:number|count|total(?! loss)) (?:number )?(?:of )?(?:[\w-]+ ){0,3}claims\b|\bcount\b.*\bclaims\b|\bkitne\b(?! (?:din|dino|ghante|hafte|mahine|saal)\b).*\bclaims?\b")
# "How many claims can I make in a policy year?" asks for a rule, not for a count of records. So does "claims amount".
RULE_RE = re.compile(r"\bclaims? (?:can|may|could|should|must)\b|\ballow|\bcovers?\b|\bcovered\b|\b(?:a|per|policy) year\b|\bamounts?\b|\bvalue\b"
                     r"|\btotal loss\b|\b(?:phone|telephone|mobile|contact|helpline|toll-free) number\b")

STATUS = [("referred", r"(?:waiting |pending )?(?:for|with) (?:a |the )?claims? managers?(?:'s)?(?: approval| decision)?|referred(?: to (?:a |the )?claims? managers?)?"),
          ("settled", r"settled?|paid(?: out)?"), ("rejected", r"reject(?:ed)?|declined|denied"), ("approved", r"approved?"),
          ("assessed", r"assessed"), ("surveyed", r"surveyed"), ("intimated", r"intimated|reported|registered")]
OPEN = ("intimated", "surveyed", "assessed", "approved", "referred")

M = "|".join(sorted(MONTHS, key=len, reverse=True))
DAY = (rf"(?:\d{{4}}-\d{{1,2}}-\d{{1,2}}|\d{{1,2}}/\d{{1,2}}/\d{{4}}|\d{{1,2}}(?:st|nd|rd|th)? (?:of )?(?:{M})(?: \d{{4}})?"
       rf"|(?:{M}) \d{{1,2}}(?:st|nd|rd|th)?(?: \d{{4}}|(?! ?\d))|today|yesterday)")
MONTH = rf"(?:(?:{M}) \d{{4}}|(?<=in )(?:{M})|(?<=since )(?:{M})|this month|last month)"
SPAN = rf"(?:{DAY}|{MONTH}|(?:this year|last year|(?<=in )\d{{4}}|(?<=since )\d{{4}}))"

FILLER = set("""how many number count total of the a an claims claim are is was were be been have has had so far currently now right at present moment
there in from for with on by to and status state tell me give show please can you could would we us our lanesure lanesure's company all overall
altogether what what's whats which that who get got find know want exactly city desk system database records data across during dated date
i'd like need hue hua hai hain mein me ka ke ki se abhi tak kitne kitni batao still just within
case cases""".split())
OWN = set("i my mine myself do did i've".split())

CUE = r"\b(?:how many|number|count|total|tally|kitn[ei])\b"
# "how main claims": what a hurried hand or the microphone makes of "many"
MANY = "main|mani|mny|mnay|may|man|men|mean|meny|manny|maney|money|mane|manu|amny|nany|any"
DONE = "settled|paid|rejected|declined|denied|approved|assessed|surveyed|referred"
SHARES = {"percentage", "percent", "%", "average", "share", "proportion", "ratio"}
OTHERS = "garages|customers|policies|policyholders|surveyors|surveys|payments|grievances|complaints|estimates"
WORDS = ["claims", "claim", "settled", "rejected", "approved", "declined", "denied", "assessed", "surveyed", "referred", "intimated",
         "reported", "registered", "number", "manager"] + [m for m in MONTHS if len(m) >= 5]
REAL_WORDS = set("settle approve approver approvers approves settles denies claimed match".split())      # one letter away, but not typos
OLD_NAMES = {"bangalore": "bengaluru", "bombay": "mumbai", "madras": "chennai", "mysore": "mysuru", "poona": "pune", "new delhi": "delhi"}


def span(text):
    """(first day, last day) of one date phrase, or None. A date without a year means its latest past occurrence."""
    t = text.strip()
    if t in ("today", "yesterday"):
        d = TODAY - dt.timedelta(days=t == "yesterday")
        return d, d
    if t in ("this year", "last year") or re.fullmatch(r"\d{4}", t):
        y = int(t) if t.isdigit() else TODAY.year - (t == "last year")
        return dt.date(y, 1, 1), dt.date(y, 12, 31)
    year = re.search(r"\b(\d{4})\b", t)
    try:
        if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", t):
            d = dt.date(*map(int, m.groups()))
            return d, d
        if m := re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", t):          # day first, as in India
            d = dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
            return d, d
        if t in ("this month", "last month"):
            last = TODAY.replace(day=1) - dt.timedelta(days=1)
            y, mon = (TODAY.year, TODAY.month) if t == "this month" else (last.year, last.month)
            day = None
        else:
            mon = MONTHS[re.search(rf"\b({M})\b", t).group(1)]
            m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\b", t)
            day = int(m.group(1)) if m else None
            y = int(year.group(1)) if year else TODAY.year
            if not year and dt.date(y, mon, day or 1) > TODAY:
                y -= 1
        if day:
            return dt.date(y, mon, day), dt.date(y, mon, day)
        return dt.date(y, mon, 1), dt.date(y, mon, calendar.monthrange(y, mon)[1])
    except ValueError:            # 31 February
        return None


def near(a, b):
    """True when one slip of the finger turns a into b: a letter missing, added or wrong, or two neighbours swapped."""
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        return len(diff) == 1 or len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]]
    short, long = sorted((a, b), key=len)
    return len(long) == len(short) + 1 and any(long[:i] + long[i + 1:] == short for i in range(len(long)))


def tidy(question, cities):
    """(question in lower case with its typos corrected, [(typed, read as)]). Only words that decide a count are corrected, by one
    slip at most and never in the first letter, so "unsettled" or another city such as Nagpur stays as typed."""
    q = re.sub(r"\s+", " ", question.lower().replace("’", "'")).strip()
    q = re.sub(r"\bno\.? of\b", "number of", q)
    q = re.sub(r"\bi (?:want|need|wish|would like) to know\b", "tell me", q)
    known = {c.lower() for c in cities}
    fixes = []

    def swap(m, new):
        if m.group(0) != new:
            fixes.append((m.group(0), new))
        return new

    for old, new in OLD_NAMES.items():
        if new in known:
            q = re.sub(rf"\b{old}\b", lambda m: swap(m, new), q)
    targets = WORDS + [c for c in known if len(c) >= 4]
    fine = set(targets) | FILLER | OWN | REAL_WORDS

    def word(m):
        w = m.group(0)
        if len(w) < 4 or w in fine:
            return w
        return swap(m, next((t for t in targets if t[0] == w[0] and near(w, t)), w))
    q = re.sub(r"[a-z]+", word, q)
    if not re.search(r"\bclaims be\b", q):                      # "How may claims be reported?" is spelled correctly
        q = re.sub(rf"(?<=\bhow )(?:{MANY})(?= (?:[\w-]+ ){{0,2}}(?:claims?|cases)\b| (?:were |are |got )?(?:{DONE})\b)", lambda m: swap(m, "many"), q)
        q = re.sub(r"(?<=\bhow )much(?= claims\b)", "many", q)
    q = re.sub(r"\bh(?:w|wo|o|oe|ow+)(?= many\b)", "how", q)
    return q, fixes


def kind(question, cities, customer):
    """What a tidied question asks of the claim records: "count", "list" (which claims), "other" (a count of something
    else), or None when it is not about the records."""
    q = question
    if RULE_RE.search(q):
        return None
    if COUNT_RE.search(q):
        return "count"
    p = parse(q, cities, customer)
    subject = re.search(r"\b(?:claims?|cases)\b", q)
    if re.search(CUE, q):
        if not p["unknown"] and (subject or p["statuses"]):
            return "count"
        if re.search(r"\b(?:how many|kitn[ei]|number of|count of) (?:[\w-]+ )?(?:claim|cases)\b", q) and (p["statuses"] or p["city"]):
            return "count"
        if re.search(rf"\b(?:how many|number of) (?:[\w-]+ )?(?:{OTHERS})\b", q) and (p["city"] or re.search(r"\bare there\b|\bdo we have\b", q)):
            return "other"
        return None
    if not re.search(r"\bclaims\b", q):
        return None
    if set(p["unknown"]) & SHARES and set(p["unknown"]) <= SHARES and (p["statuses"] or p["city"]):
        return "other"
    lists = re.search(r"\b(?:list|show|which)\b", q)
    if lists and p["unknown"] in ([], ["list"]) and (p["city"] or p["start"] or p["statuses"] and lists.group(0) != "which"):
        return "list"
    # "Settled claims in Pune?": nothing but a status, a city or a date. "How are claims settled in Pune?" asks for a rule.
    if not p["unknown"] and (p["city"] or p["start"]) and not re.search(
            r"\b(?:how|who|which|when|why|settle|approve|reject)\b|^(?:is|are|was|were|do|does|did|has|have|will|would)\b", q):
        return "count"
    return None


def parse(question, cities, customer):
    """{statuses, city, start, end, event, unknown}. start and end are None when no date is asked for."""
    q = " " + re.sub(r"[?!,;:\"“”]|\.(?!\d)", " ", question.lower().replace("’", "'")) + " "
    q = re.sub(r"\s+", " ", q)
    out = {"statuses": [], "city": None, "start": None, "end": None, "event": None, "unknown": []}

    def take(pattern):
        nonlocal q
        m = re.search(pattern, q)
        if m:
            q = q[:m.start()] + " | " + q[m.end():]
        return m

    take(r"\b(?:as of|as on|until|till|up to) (?:today|now|date)\b|\bto date\b")
    if re.search(r"\b(?:are|is)\b", q) and not re.search(r"\b(?:was|were|been|got)\b", q):
        take(r"\btoday\b")                                       # "are waiting today" means now

    if m := take(rf"\b(?:between|from) ({SPAN}) (?:and|to|till|until) ({SPAN})(?!\w)"):
        a, b = span(m.group(1)), span(m.group(2))
        out["start"], out["end"] = (a[0], b[1]) if a and b and a[0] <= b[1] else (None, None)
        if not out["start"]:
            out["unknown"].append(m.group(0).strip())
    elif m := take(rf"\b(since|after|before|until|till|up to) ({SPAN})(?!\w)"):
        s = span(m.group(2)); w = m.group(1); one = dt.timedelta(days=1)
        if s:
            out["start"] = s[0] if w == "since" else s[1] + one if w == "after" else dt.date(2000, 1, 1)
            out["end"] = TODAY if w in ("since", "after") else s[0] - one if w == "before" else s[1]
            if out["start"] > out["end"]:                        # after a day that is still to come
                out["end"] = out["start"]
        else:
            out["unknown"].append(m.group(0).strip())
    elif m := take(rf"\b{SPAN}(?!\w)"):
        s = span(m.group(0))
        if s:
            out["start"], out["end"] = s
        else:
            out["unknown"].append(m.group(0).strip())

    for name, pat in STATUS:
        if take(rf"\b(?:{pat})\b"):
            out["statuses"].append(name)
    if take(r"\b(?:open|active)\b"):
        out["statuses"] = sorted(set(out["statuses"]) | set(OPEN))
    for c in cities:
        if take(rf"\b{re.escape(c.lower())}\b"):
            if out["city"]:
                out["unknown"].append(c)
            out["city"] = out["city"] or c
    if out["start"]:
        if take(r"\b(?:loss(?:es)?|accidents?|happened|occurred)\b"):
            out["event"] = "loss"
        elif out["statuses"] in ([], ["intimated"]):             # "reported in November" is a date, not today's status
            out["event"], out["statuses"] = "reported", []
    known = FILLER | (OWN if customer else {"do", "did"})
    if len(out["statuses"]) > 1:
        known |= {"or"}
    out["unknown"] += [w for w in re.findall(r"[^\s|]+", q) if w not in known]
    return out


def when(start, end):
    if start == end:
        return f"on {fmt_date(start)}"
    if start.year == 2000:
        return f"up to {fmt_date(end)}"
    return f"from {fmt_date(start)} to {fmt_date(end)}"
