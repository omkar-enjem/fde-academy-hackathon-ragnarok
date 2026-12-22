"""Reads a "how many claims" question: which status, city and dates it asks for. No AI model is used.

Every word that is not understood is returned in `unknown`, so the assistant can say what it cannot count by
instead of leaving that condition out."""
import calendar
import datetime as dt
import re

from tools import MONTHS, TODAY, fmt_date

COUNT_RE = re.compile(r"\bhow many (?!days|hours|weeks|months|years|times|working)(?:[\w-]+ ){0,3}claims\b"
                      r"|\b(?:number|count|total) (?:number )?(?:of )?(?:[\w-]+ ){0,3}claims\b|\bcount\b.*\bclaims\b|\bkitne\b.*\bclaims?\b")
# "How many claims can I make in a policy year?" asks for a rule, not for a count of records. So does "claims amount".
RULE_RE = re.compile(r"\bclaims? (?:can|may|could|should|must)\b|\ballow|\bcovers?\b|\bcovered\b|\b(?:a|per|policy) year\b|\bamounts?\b|\bvalue\b")

STATUS = [("referred", r"(?:waiting |pending )?(?:for|with) (?:a |the )?claims? managers?(?:'s)?(?: approval| decision)?|referred(?: to (?:a |the )?claims? managers?)?"),
          ("settled", r"settled?|paid(?: out)?"), ("rejected", r"rejected|declined|denied"), ("approved", r"approved"),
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
i'd like need hue hua hai hain mein me ka ke ki se abhi tak kitne batao still just within""".split())
OWN = set("i my mine myself do did i've".split())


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


def is_count(question):
    q = question.lower()
    return bool(COUNT_RE.search(q)) and not RULE_RE.search(q)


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
