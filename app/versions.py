"""Which policy wording a question is about. No AI model is used.

The policy start date picks the wording (clause A2), and a question can give that date in many ways: "started on 1 June 2025",
"bought in Aug 2026", "01/06/2025", "starts today", "3 months ago". A date of a loss or a report is not a start date, so every
date is read together with the words around it."""
import datetime as dt
import re

import counts
from tools import MONTHS, TODAY

SHORT = {m[:3]: m for m in MONTHS} | {"sept": "september"}
START = r"\b(?:start\w*|commenc\w*|began|begin\w*|begun|bought|buy\w*|purchas\w*|took|taken|issued|renew\w*|incept\w*|effective|valid|polic(?:y|ies)|shuru|kharid\w*)\b"
EVENT = (r"\b(?:accidents?|loss(?:es)?|lost|crash\w*|collision|happen\w*|occur\w*|damag\w*|report\w*|intimat\w*|repair\w*|flood\w*|expir\w*|end(?:s|ed|ing)?|"
         r"claim\w*|circular|endorsement|call\w*|complain\w*|garage|cashless|estimate|photo\w*|survey\w*)\b")
NUMBERS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())} | {"a": 1, "an": 1}
AGO = rf"(?:\d+|{'|'.join(NUMBERS)}) (?:day|week|month|year)s? ago"
DATE_RE = re.compile(rf"\b(?:{AGO}|tomorrow|{counts.SPAN})(?!\w)")
VERSION_RE = re.compile(r"\b(?:version|wording|v)[ .-]?(\d)\b|(?<=[345]) ?(?:,|and|or|vs\.?|to|&) ?v?([345])\b(?! ?(?:%|\d|days|hours|months|years|km))")


def plain(text):
    """Lower case, with dates in the forms that counts.span reads."""
    q = re.sub(r"\s+", " ", text.lower().replace("’", "'"))
    q = re.sub(r"(?<=\d),(?= ?\d{4}\b)|(?<=[a-z]),(?= ?\d{4}\b)", " ", q)
    q = re.sub(r"\b(\d{1,2})[-./](\d{1,2})[-./](\d{4}|\d{2})\b", lambda m: f"{m[1]}/{m[2]}/{m[3] if len(m[3]) == 4 else '20' + m[3]}", q)
    names = "|".join(sorted(SHORT, key=len, reverse=True))
    q = re.sub(rf"(?<=\d)(?:-| )?({names})\b\.?-?", lambda m: f" {SHORT[m[1]]} ", q)
    q = re.sub(rf"(?<=\d(?:st|nd|rd|th)) ?({names})\b\.?", lambda m: f" {SHORT[m[1]]} ", q)
    q = re.sub(rf"\b({names})\b\.?(?= ?\d)", lambda m: SHORT[m[1]], q)
    q = re.sub(rf"(\d{{1,2}}(?:st|nd|rd|th)? (?:of )?(?:{counts.M})) '?(2\d)\b(?! ?(?:\d|%|days|hours))", r"\1 20\2", re.sub(r"\s+", " ", q))
    return q


def span(text):
    if text == "tomorrow":
        return TODAY + dt.timedelta(days=1), TODAY + dt.timedelta(days=1)
    if m := re.fullmatch(r"(\w+) (day|week|month|year)s? ago", text):
        n = int(m[1]) if m[1].isdigit() else NUMBERS[m[1]]
        if m[2] in ("day", "week"):
            d = TODAY - dt.timedelta(days=n * (7 if m[2] == "week" else 1))
        else:
            months = TODAY.year * 12 + TODAY.month - 1 - n * (12 if m[2] == "year" else 1)
            d = dt.date(months // 12, months % 12 + 1, min(TODAY.day, 28))
        return d, d
    return counts.span(text)


def dates(question):
    """(policy start as (first day, last day) or None, day of the event or None)"""
    q, start, event, last = plain(question), None, None, 0
    for m in DATE_RE.finditer(q):
        s = span(m.group(0))
        if not s:
            continue
        before, after = q[last:m.start()][-70:], q[m.end():][:35]
        last = m.end()
        cue = [c for c in re.finditer(f"({START})|({EVENT})", before)][-1:] or [c for c in re.finditer(f"({START})|({EVENT})", after)][:1]
        if cue and cue[0].group(1):
            word = re.search(r"(on or after|on or before|before|after)\W*$", before)
            if word and word[1] == "before":
                s = (s[0] - dt.timedelta(days=1),) * 2
            elif word and word[1] == "after":
                s = (s[1] + dt.timedelta(days=1),) * 2
            elif word:
                s = (s[0], s[0])
            start = start or s
        elif s[0] == s[1]:
            event = event or s[0]
    return start, event


def named(question):
    """The wording versions a question names: "version 3", "v4", "versions 3, 4 and 5"."""
    q = re.sub(r"\bversions\b", "version", question.lower())
    found = [m[1] or m[2] for m in VERSION_RE.finditer(q)]
    if not re.search(r"\b(?:version|wording|v)[ .-]?\d", q):
        return []
    return ["v" + n for n in dict.fromkeys(found)]
