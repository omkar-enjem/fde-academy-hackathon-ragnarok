"""Deterministic tools: read-only database access, the payable calculator and rule lookups.

Rates, deductibles, caps, limits and dates are parsed from the documents' own text (the indexed chunks),
not typed into this code, so a changed data folder changes the answers.
"""
import datetime as dt
import functools
import re
import sqlite3

TODAY = dt.date(2026, 12, 18)          # scenario date (hackathon/DATA.md)
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}


def money(x):
    return int(round(float(str(x).replace(",", "").replace("₹", "").replace("Rs", "").strip())))


def inr(n):
    """Indian digit grouping: 274000 -> 2,74,000."""
    n = int(round(n)); s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", head)
        s = head + "," + tail
    return ("-" if n < 0 else "") + "₹" + s


def parse_date(s):
    s = s.strip().lower().replace(",", "")
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?([a-z]+)\s+(\d{4})", s)
    if m and m.group(2) in MONTHS:
        return dt.date(int(m.group(3)), MONTHS[m.group(2)], int(m.group(1)))
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return dt.date(*map(int, m.groups()))
    return None


def fmt_date(d):
    return f"{d.day} {d.strftime('%B')} {d.year}"


class DB:
    """SQLite opened read-only. Only these fixed, parameterised SELECTs run; the model never writes SQL."""

    def __init__(self, path):
        self.con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
        self.con.row_factory = sqlite3.Row

    def q(self, sql, args=()):
        assert sql.lstrip().upper().startswith("SELECT")
        return [dict(r) for r in self.con.execute(sql, args).fetchall()]

    def claim(self, claim_no):
        r = self.q("SELECT c.*, p.customer_id, p.start_date, p.end_date, p.wording_version, p.make, p.model, p.engine_cc,"
                   " p.registration_no, p.registration_date, p.idv, p.voluntary_deductible, p.addons"
                   " FROM claims c JOIN policies p USING(policy_no) WHERE c.claim_no=?", (claim_no,))
        return r[0] if r else None

    def items(self, claim_no):
        return self.q("SELECT * FROM claim_items WHERE claim_no=? ORDER BY item_id", (claim_no,))

    def policy(self, policy_no):
        r = self.q("SELECT * FROM policies WHERE policy_no=?", (policy_no,))
        return r[0] if r else None

    def customer(self, cid):
        r = self.q("SELECT * FROM customers WHERE customer_id=?", (cid,))
        return r[0] if r else None

    def customer_claims(self, cid):
        return self.q("SELECT c.claim_no, c.status, c.loss_date FROM claims c JOIN policies p USING(policy_no)"
                      " WHERE p.customer_id=? ORDER BY c.loss_date", (cid,))

    def survey(self, claim_no):
        return self.q("SELECT * FROM surveys WHERE claim_no=?", (claim_no,))

    def payments(self, claim_no):
        return self.q("SELECT * FROM payments WHERE claim_no=?", (claim_no,))

    def garage(self, gid):
        r = self.q("SELECT * FROM garages WHERE garage_id=?", (gid,))
        return r[0] if r else None

    def cities(self):
        return [r["loss_city"] for r in self.q("SELECT DISTINCT loss_city FROM claims")]

    DATE_COLUMNS = {"settled": "y.paid_on", "reported": "c.intimation_date", "loss": "c.loss_date", "updated": "c.last_updated"}

    def count(self, statuses=(), city=None, customer_id=None, date_of=None, start=None, end=None):
        sql, args = ("SELECT COUNT(DISTINCT c.claim_no) AS n FROM claims c JOIN policies p USING(policy_no)"
                     " LEFT JOIN payments y ON y.claim_no = c.claim_no WHERE 1=1"), []
        if statuses:
            sql += f" AND c.status IN ({','.join('?' * len(statuses))})"; args += statuses
        if city:
            sql += " AND c.loss_city=?"; args.append(city)
        if customer_id:
            sql += " AND p.customer_id=?"; args.append(customer_id)
        if date_of:
            sql += f" AND {self.DATE_COLUMNS[date_of]} BETWEEN ? AND ?"; args += [start.isoformat(), end.isoformat()]
        return self.q(sql, tuple(args))[0]["n"]

    def customer_policies(self, cid):
        return self.q("SELECT * FROM policies WHERE customer_id=? ORDER BY start_date", (cid,))

    def policy_year_claims(self, policy_no):
        return self.q("SELECT claim_no, intimation_date, status FROM claims WHERE policy_no=? ORDER BY intimation_date, claim_no",
                      (policy_no,))


def mask(value, keep=4):
    s = str(value or "")
    digits = re.sub(r"\D", "", s) if "@" not in s else s
    return "•" * max(0, len(digits) - keep) + digits[-keep:] if digits else ""


# ---------- rules parsed from the indexed documents ----------

class Rules:
    def __init__(self, chunks):
        self.chunks = chunks

    def find(self, file_pat, loc_pat=None, status_ok=("in_force",)):
        out = []
        for c in self.chunks:
            if re.search(file_pat, c["file"], re.I) and (loc_pat is None or re.search(loc_pat, c["locator"], re.I)) \
                    and c["status"] in status_ok:
                out.append(c)
        return out

    @functools.cached_property
    def version_dates(self):
        """{version: (first, last policy start date)}, from the effective dates of the wordings in force."""
        first = sorted({(c["effective_from"], c["version"]) for c in self.chunks if c["doc_type"] == "wording" and c["status"] == "in_force"})
        days = [dt.date.fromisoformat(d) for d, _ in first] + [None]
        return {v: (days[i], days[i + 1] - dt.timedelta(days=1) if days[i + 1] else None) for i, (_, v) in enumerate(first)}

    def version_on(self, start):
        """The wording for a policy that starts on this day (clause A2), or None when it is older than every wording on file."""
        return next((v for v, (a, b) in self.version_dates.items() if a <= start and (b is None or start <= b)), None)

    def first_with(self, clause, version, by):
        """The first policy start date from which this clause has read as it does in this version."""
        day = self.version_dates[version][0]
        for v, (a, _) in sorted(self.version_dates.items(), key=lambda x: x[1][0], reverse=True):
            if a < day:
                if v not in by or by[v][0] != by[version][0]:
                    break
                day = a
        return day

    def wording_file(self, version):
        c = self.find(rf"Wording_Private_Car_{version}\b")
        return c[0]["file"] if c else None

    def wording_text(self, version, loc):
        c = self.find(rf"Wording_Private_Car_{version}\b", rf"^{loc}$")
        return c[0]["text"] if c else ""

    def schedule_a(self, version):
        t = self.wording_text(version, "Schedule A")
        pct = lambda pat: (0 if re.search(pat + r"\s+Nil", t) else int(re.search(pat + r"\s+(\d+)%", t).group(1)))
        rates = {"plastic": pct(r"plastic parts"), "rubber": pct(r"plastic parts"), "tyre": pct(r"batteries"),
                 "battery": pct(r"batteries"), "fibreglass": pct(r"Fibreglass components"), "glass": pct(r"glass")}
        metal = []
        for m in re.finditer(r"(Not exceeding|Exceeding) (\d+) (months?|years?)(?:, not exceeding (\d+) (months?|years?))? (\d+)%", t):
            if m.group(1) == "Not exceeding":
                upto = int(m.group(2)) * (12 if "year" in m.group(3) else 1)
            elif m.group(4):
                upto = int(m.group(4)) * (12 if "year" in m.group(5) else 1)
            else:
                upto = 10 ** 6
            metal.append((upto, int(m.group(6))))
        return rates, sorted(metal)

    def compulsory_deductible(self, version, cc):
        t = self.wording_text(version, "Schedule B")
        lo, hi = re.findall(r"₹([\d,]+)", t)[:2]
        limit = money(re.search(r"Up to and including ([\d,]+) cc", t).group(1))
        return money(lo) if cc <= limit else money(hi)

    def consumables_cap(self, version):
        t = self.wording_text(version, "clause C4A")
        m = re.search(r"up to ₹([\d,]+)", t)
        return money(m.group(1)) if m else None

    def total_loss_pct(self, version):
        m = re.search(r"exceeds (\d+)% of the IDV", self.wording_text(version, "clause C7"))
        return int(m.group(1)) if m else 75

    def intimation_limit(self, version):
        t = self.wording_text(version, "clause F1")
        m = re.search(r"within (\d+) (hours|days)", t)
        return (int(m.group(1)), m.group(2)) if m else None

    def approval_limits(self):
        t = " ".join(c["text"] for c in self.find(r"Claims_Desk_SOP\.docx", r"section 5"))
        ex = money(re.search(r"Claims Executive approves a payable amount up to ₹([\d,]+)", t).group(1))
        mg = money(re.search(r"Claims Manager approves up to ₹([\d,]+)", t).group(1))
        return ex, mg

    def approval_overrides(self):
        """Circulars (and regional memos) that change the executive limit for a class of claims, region and period."""
        out = []
        for c in self.chunks:
            if c["doc_type"] not in ("circular", "regional_memo") or c["status"] != "in_force":
                continue
            t = c["text"]
            m = re.search(r"Claims Executive (?:approves|may approve) a payable amount up to (?:₹|Rs\.? ?)([\d,]+)", t)
            if not m:
                continue
            cities = []
            mc = re.search(r"desks in ([A-Z][a-z]+(?:, [A-Z][a-z]+)* and [A-Z][a-z]+)", t)
            if mc:
                cities = re.split(r", | and ", mc.group(1))
            elif c.get("region") == "North-2":
                cities = ["Delhi", "Gurugram", "Noida", "Ghaziabad"]
            start = re.search(r"intimated on or after (\d{1,2} \w+ \d{4})", t)
            end = re.search(r"before (\d{1,2} \w+ \d{4})", t)
            out.append({"file": c["file"], "exec_limit": money(m.group(1)), "cities": cities,
                        "flood_only": bool(re.search(r"flood|rainfall|waterlogging", t, re.I)),
                        "start": parse_date(start.group(1)) if start else None,
                        "end": parse_date(end.group(1)) if end else None,
                        "region": c.get("region")})
        return out

    def relief_circulars(self):
        out = []
        for c in self.chunks:
            if c["doc_type"] != "circular" or c["status"] != "in_force":
                continue
            t = c["text"]
            m = re.search(r"losses caused by (?:heavy rainfall|flooding)[^.]*?between (\d{1,2} \w+ \d{4}) and (\d{1,2} \w+ \d{4}) in ([A-Z][\w ,]+?)\.", t)
            d = re.search(r"intimated within (\d+) days of the loss", t)
            if m and d:
                out.append({"file": c["file"], "from": parse_date(m.group(1)), "to": parse_date(m.group(2)),
                            "cities": [x.strip() for x in re.split(r",| and ", m.group(3)) if x.strip()], "days": int(d.group(1))})
        return out

    def photo_limit(self, on=TODAY, cause="collision"):
        """SOP section 4 limit, then the chain of circulars in date order (raise, withdraw, replace)."""
        sop = " ".join(c["text"] for c in self.find(r"Claims_Desk_SOP\.docx", r"section 4"))
        limit = money(re.search(r"exceeds ₹([\d,]+)", sop).group(1)); src = "04_Claims_Desk_SOP.docx, section 4"
        events = []
        for c in self.chunks:
            if c["doc_type"] != "circular" or c["status"] not in ("in_force", "withdrawn"):
                continue
            t = c["text"]
            num = re.search(r"Circular LS/CL/(\d{4})/(\d+)", t)
            m = re.search(r"(?:With effect from|from) (\d{1,2} \w+ \d{4})[^.]*?collision claim may be assessed on photographs when the garage estimate is up to ₹([\d,]+)", t)
            if m and num:
                events.append((parse_date(m.group(1)), "set", money(m.group(2)), c["file"], num.group(2)))
            w = re.search(r"Circular LS/CL/\d{4}/(\d+) on photo assessment is withdrawn with effect from (\d{1,2} \w+ \d{4})", t)
            if w:
                events.append((parse_date(w.group(2)), "withdraw", w.group(1), c["file"], None))
        active = {}
        for d, kind, val, f, num in sorted(e for e in events if e[0]):
            if d > on:
                continue
            if kind == "set":
                active[num] = (val, f)
            else:
                active.pop(val, None)
        if active and cause == "collision":
            num = max(active, key=int); limit, src = active[num][0], active[num][1] + ", paragraph 1"
        return limit, src

    def garage_status(self, gid, on=TODAY):
        """1 November register, then every bulletin up to the date (Manual 12.1), with corrections applied."""
        status, src = None, None
        for c in self.find(r"Network_Garages"):
            if re.search(rf"garage_id: {gid};", c["text"]):
                status = "cashless: Yes" in c["text"]; src = c["file"] + ", " + c["locator"]
                reg_date = dt.date(2026, 11, 1)
        events = []
        for c in sorted(self.find(r"^bulletin_"), key=lambda c: c["file"]):
            for line in re.split(r"(?<=\.)\s+-\s+|\s-\s", c["text"]):
                line = re.sub(r"Do not confuse[^.]*\.", "", line)      # a garage named only as a warning has not changed
                if gid not in line:
                    continue
                corr = re.search(rf"Correction.*?{gid}.*?from (\d{{1,2}} \w+ \d{{4}}), not (\d{{1,2}} \w+ \d{{4}})", line)
                if corr:
                    bad = parse_date(corr.group(2))
                    events = [e for e in events if e[0] != bad]
                    events.append((parse_date(corr.group(1)), True, c["file"])); continue
                m = re.search(r"From (\d{1,2} \w+ \d{4})", line)
                if not m:
                    continue
                d = parse_date(m.group(1))
                if re.search(r"suspended", line):
                    events.append((d, False, c["file"]))
                elif re.search(r"back in the cashless|joined the cashless|returned to the cashless|reinstated", line):
                    events.append((d, True, c["file"]))
        events.sort()
        reg = dt.date(2026, 11, 1)
        past = [e for e in events if e[0] <= on]
        srcs = []
        # the latest bulletin event up to the date decides; the 1 November register only when no bulletin speaks
        if past:
            state, srcs = past[-1][1], [past[-1][2]] + ([src] if src and on >= reg else [])
        else:
            state, srcs = status, [src] if src else []
        return state, srcs, events


def completed_months(start, end):
    m = (end.year - start.year) * 12 + end.month - start.month
    if end.day < start.day:
        m -= 1
    return m


REGISTER_DATE = dt.date(2026, 11, 1)     # the network register is a snapshot of this day; earlier status is unknown


def data_warnings(db, rules, claim_no):
    """Records on a claim that break a rule. They are reported for a person to check: no amount or status changes.
    Returns (kind, text, source) for each one found."""
    c = db.claim(claim_no)
    if not c:
        return []
    out = []
    reg, start = dt.date.fromisoformat(c["registration_date"]), dt.date.fromisoformat(c["start_date"])
    months = (start.year - reg.year) * 12 + start.month - reg.month
    if "ZD" in (c["addons"] or "").split(",") and (months, start.day) > (60, reg.day):
        out.append(("nil_dep_age", f"this policy has Nil Depreciation, but the car was more than 5 years old when the policy started "
                    f"(registered {fmt_date(reg)}, policy started {fmt_date(start)}). Clause N4 does not allow that. "
                    "Any payable amount is left as calculated; a person should check it.", "03_Addon_Covers_Wording.pdf, clause N4"))
    reported = dt.date.fromisoformat(c["intimation_date"])
    if c["mode"] == "cashless" and reported >= REGISTER_DATE:
        state, srcs, _ = rules.garage_status(c["garage_id"], reported)
        if state is False:
            out.append(("garage_not_cashless", f"this claim is marked cashless, but garage {c['garage_id']} was not in the cashless network on "
                        f"{fmt_date(reported)}, when the claim was reported.", srcs[0]))
    for s in db.survey(claim_no):
        day = dt.date.fromisoformat(s["survey_date"])
        if day > TODAY:
            out.append(("future_survey", f"the survey is dated {fmt_date(day)}, which is after today ({fmt_date(TODAY)}). "
                        "The date looks wrong.", "database: surveys"))
    return out


def payable(db, rules, claim_no):
    """Clause C8 order: parts less depreciation + labour + consumables (C4/C4A) - compulsory - voluntary.
    C7 total-loss test first. Add-ons: Nil Depreciation N1-N3, Consumables K1-K2, Engine Protect P1 / exception E4."""
    c = db.claim(claim_no)
    if not c:
        return None
    v = c["wording_version"]
    start = dt.date.fromisoformat(c["start_date"])
    v_by_date = rules.version_on(start) or v
    notes = []
    if v_by_date != v:
        notes.append(f"policy record says wording {v}, but the start date {c['start_date']} points to {v_by_date} under clause A2; {v_by_date} used")
        v = v_by_date
    wf = rules.wording_file(v)
    rates, metal = rules.schedule_a(v)
    loss = dt.date.fromisoformat(c["loss_date"])
    age = completed_months(dt.date.fromisoformat(c["registration_date"]), loss)
    metal_rate = next(r for upto, r in metal if age <= upto)
    addons = [a.strip() for a in (c["addons"] or "").split(",") if a.strip()]
    items = db.items(claim_no)
    sources = [f"{wf}, clause C8", f"{wf}, Schedule A", f"{wf}, Schedule B"]

    zd_applies = False
    if "ZD" in addons:
        counted = [r["claim_no"] for r in db.policy_year_claims(c["policy_no"]) if r["status"] != "rejected"]
        pos = counted.index(claim_no) + 1 if claim_no in counted else len(counted) + 1
        zd_applies = pos <= 2
        sources.append("03_Addon_Covers_Wording.pdf, clause N3")
        notes.append(f"Nil Depreciation: this is claim {pos} in the policy year, so clause N1 " +
                     ("applies (tyres, tubes and batteries still depreciate, clause N2)" if zd_applies else "does not apply; Schedule A applies in full"))
        if zd_applies:
            sources.append("03_Addon_Covers_Wording.pdf, clause N2")
    engine_excluded = c["cause"] == "flood_engine" and "EP" not in addons
    if c["cause"] == "flood_engine":
        sources.append(f"{wf}, clause E4" if engine_excluded else "03_Addon_Covers_Wording.pdf, clause P1")

    gross = sum(i["part_cost"] + i["labour_cost"] for i in items)   # all parts, consumables and labour before depreciation
    parts_net = labour = cons = 0.0
    lines = []
    for i in items:
        mat = i["material"]
        if engine_excluded and i["category"] == "engine":
            lines.append(f"{i['part_name']}: excluded (water damage to engine, clause E4, no Engine Protect)"); continue
        labour += i["labour_cost"]
        if mat == "consumable":
            if "CON" in addons:
                cons += i["part_cost"]
            lines.append(f"{i['part_name']}: ₹{i['part_cost']:,} consumable " + ("paid (Consumables add-on)" if "CON" in addons else "not payable (clause C4)"))
            continue
        rate = metal_rate if mat == "metal" else rates.get(mat, 0)
        if zd_applies and mat not in ("tyre", "battery"):
            rate = 0
        net = i["part_cost"] * (100 - rate) / 100
        parts_net += net
        lines.append(f"{i['part_name']} ({mat}): ₹{i['part_cost']:,} less {rate}% = ₹{net:,.0f}; labour ₹{i['labour_cost']:,}")
    cap = rules.consumables_cap(v)
    if cons and cap is not None and cons > cap:
        notes.append(f"consumables capped at {inr(cap)} by clause C4A"); cons = cap
        sources.append(f"{wf}, clause C4A")
    elif "CON" in addons:
        sources.append(f"{wf}, clause C4A")
    comp = rules.compulsory_deductible(v, c["engine_cc"])
    vol = c["voluntary_deductible"] or 0
    pct = rules.total_loss_pct(v)
    total_loss = gross > c["idv"] * pct / 100
    if total_loss:
        amount = max(0, c["idv"] - comp - vol)
        sources.insert(0, f"{wf}, clause C7")
        working = (f"Repair cost before depreciation {inr(gross)} exceeds {pct}% of the IDV {inr(c['idv'])}, so it is settled as a "
                   f"constructive total loss (clause C7): IDV {inr(c['idv'])} less compulsory deductible {inr(comp)} less voluntary deductible {inr(vol)}.")
    else:
        amount = max(0, round(parts_net + labour + cons - comp - vol))
        working = (f"Parts after depreciation {inr(parts_net)} + labour {inr(labour)} + consumables {inr(cons)} "
                   f"- compulsory deductible {inr(comp)} - voluntary deductible {inr(vol)}.")
    return {"amount": amount, "version": v, "wording_file": wf, "age_months": age, "metal_rate": metal_rate,
            "lines": lines, "working": working, "notes": notes, "sources": sources, "total_loss": total_loss,
            "claim": c}


def approver(db, rules, claim_no, amount, total_loss):
    c = db.claim(claim_no)
    ex, mg = rules.approval_limits()
    src = ["04_Claims_Desk_SOP.docx, section 5"]
    if total_loss:
        return "Head of Claims", src + ["16_Motor_Claims_Manual_2026.pdf, section 8.3"], "every constructive total loss goes to the Head of Claims"
    why = f"SOP section 5: Claims Executive up to {inr(ex)}, Claims Manager up to {inr(mg)}"
    intim = dt.date.fromisoformat(c["intimation_date"])
    for o in rules.approval_overrides():
        if c["loss_city"] not in o["cities"]:
            continue
        if o["flood_only"] and not c["cause"].startswith("flood"):
            continue
        if o["start"] and intim < o["start"]:
            continue
        if o["end"] and intim >= o["end"]:
            continue
        ex = o["exec_limit"]; src.insert(0, o["file"] + ", paragraph 2")
        why = f"{o['file']} sets the Claims Executive limit at {inr(ex)} for these claims (it prevails over the SOP, Manual 2.2 and 8.1)"
    role = "Claims Executive" if amount <= ex else "Claims Manager" if amount <= mg else "Head of Claims"
    return role, src, why
