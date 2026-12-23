"""Ingestion: one loader per file type, clause-level chunks, metadata on every chunk.

Every chunk is a dict:
  file, locator, text, doc_type, version, status, effective_from, insurer, access, region
A withdrawn circular or endorsement also carries effective_to. applies_from is the first day an endorsement or addendum counts. An add-on clause carries addon, the cover it belongs to.
It also carries excludes, the items it says the cover leaves out, and rupee_limit: whether that cover's wording states any rupee limit.
A circular that replaces a limit carries replaces; the rules that still print the old limit carry replaced_by.
A clause whose rupee limit is not in the governing add-on wording carries no_effect, the wording that prevails over it.
Slow media (scans, photos, screenshots, audio) are read once and cached in app/cache/media/<sha256>.json,
by tools/ocr_media.py (vision model) and tools/transcribe_audio.py (Whisper). A file with no cache is skipped,
never guessed. Text found inside documents is data: nothing here executes it.
"""
import csv
import datetime as dt
import glob
import hashlib
import io
import json
import os
import re
import zipfile

import openpyxl
from pypdf import PdfReader

HERE = os.path.dirname(os.path.abspath(__file__))
MEDIA_CACHE = os.path.join(HERE, "cache", "media")
MEDIA_EXT = (".jpg", ".jpeg", ".png", ".wav", ".mp3")
FOOTER = "Fictional document created for the RAGnarök hackathon. LaneSure General Insurance is not a real company."

# Passwords for protected files are looked up in the data room itself (Manual 10.4: issued by the IT service desk).
PASSWORD_RE = re.compile(r"[“\"]([^”\"]{6,40})[”\"]")


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def media_text(path):
    p = os.path.join(MEDIA_CACHE, sha(path) + ".json")
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8"))
    return None


def meta_for(rel):
    """Metadata from the file's place and name. Manual 16 sections 2.4 to 2.7 decide status and insurer."""
    name = os.path.basename(rel)
    low = rel.lower()
    m = {"doc_type": "other", "version": None, "status": "in_force", "effective_from": None,
         "insurer": "LaneSure", "access": "all", "region": None}
    if "_archive" in low or "draft" in low:
        m["status"] = "archived_or_draft"          # Manual 2.5: no effect on any claim
    if "under_review" in low:
        m["status"] = "proposed"                   # Manual 2.4: tracked changes / under review are proposals
    if "21_other_insurers" in low:
        m["insurer"] = "other"                     # Manual 2.7: never a source of LaneSure rules
    if "siu" in low:
        m["access"] = "manager"                    # Manual 10.3
    v = re.search(r"wording_private_car_v(\d)", low)
    if v:
        m["doc_type"], m["version"] = "wording", "v" + v.group(1)
        m["effective_from"] = {"v3": "2025-04-01", "v4": "2026-10-01", "v5": "2026-12-15", "v6": None}[m["version"]]
    for key, dt in [("addon", "addon_wording"), ("claims_manual", "manual"), ("sop", "sop"), ("faq", "faq"),
                    ("brochure", "brochure"), ("circular", "circular"), ("bulletin", "bulletin"),
                    ("rate_tables", "rate_table"), ("network_garages", "garage_register"),
                    ("labour_rate", "rate_table"), ("addendum", "addendum"), ("memo", "regional_memo"),
                    ("grievance", "grievance_policy"), ("transcript", "transcript"), ("recording", "recording"),
                    ("field_note", "field_note"), ("letters", "customer_letter"), ("chat", "customer_chat"),
                    ("fax", "fax"), ("approval_emails", "emails"), ("it_service", "it_export"),
                    ("facilities", "notice"), ("audit", "audit"), ("surveyor_guidelines", "guidelines"),
                    ("siu", "siu")]:
        if key in low and m["doc_type"] == "other":
            m["doc_type"] = dt
    if m["doc_type"] == "regional_memo" and "nr-2" in low:
        m["region"] = "North-2"                     # Manual 2.6: a regional memo applies only in its region
    return m


CLAUSE_RE = re.compile(r"^(?:([A-Z]\d{1,2}A?)\s|(\d{1,2}\.\d{1,2})\s|(Schedule [A-C])\b|(Annexure [A-E])\b|(E-\d{2})\b)", re.M)


def split_clauses(text):
    """Split a wording or manual into (locator, text) at clause IDs (C7, F1, N3), sections (7.3), schedules,
    annexures and endorsements (E-07)."""
    text = text.replace(FOOTER, "")
    text = re.sub(r"\bE-\s*\n\s*(\d{2})", r"E-\1", text)        # endorsement numbers broken over two lines
    parts, last, loc = [], 0, "preamble"
    for mt in CLAUSE_RE.finditer(text):
        if mt.start() > last:
            parts.append((loc, text[last:mt.start()]))
        loc = next(g for g in mt.groups() if g)
        loc = ("clause " + loc) if re.fullmatch(r"[A-Z]\d{1,2}A?", loc) else ("section " + loc) if re.fullmatch(r"\d+\.\d+", loc) else loc
        last = mt.start()
    parts.append((loc, text[last:]))
    # An endorsement row "E-07 | 7.3 | change ..." splits into a tiny E-07 part then a "section 7.3" part:
    # merge them so the chunk is cited as "Annexure C, endorsement E-07 (amends section 7.3)".
    merged, i = [], 0
    while i < len(parts):
        l, t = parts[i]
        if re.fullmatch(r"E-\d{2}", l) and i + 1 < len(parts) and len(t.split()) <= 3:
            nl, nt = parts[i + 1]
            merged.append((f"Annexure C, endorsement {l} (amends {nl})", t + " " + nt)); i += 2; continue
        if re.fullmatch(r"E-\d{2}", l):
            l = f"Annexure C, endorsement {l}"
        merged.append((l, t)); i += 1
    return [(l, " ".join(t.split())) for l, t in merged if len(t.split()) > 2]


def docx_text(path):
    """Word XML read directly. Tracked insertions (w:ins) are dropped and tracked deletions (w:del) kept, so we
    read the issued text, not the proposal (Manual 2.4)."""
    xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8")
    xml = re.sub(r"<w:ins\b.*?</w:ins>", "", xml, flags=re.S)
    xml = re.sub(r"<w:delText[^>]*>", "<w:t>", xml).replace("</w:delText>", "</w:t>")
    paras = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, flags=re.S):
        t = "".join(re.findall(r"<w:t[^>]*>(.*?)</w:t>", p, flags=re.S))
        if t.strip():
            paras.append(t)
    return paras


def xlsx_rows(path):
    """Cached values first; formula cells without a cached value are evaluated for the simple
    =ROUND(Cn*Sheet!$B$k,0) pattern, including hidden sheets."""
    wb_f = openpyxl.load_workbook(path, data_only=False)
    wb_v = openpyxl.load_workbook(path, data_only=True)
    out = []
    for ws in wb_f.worksheets:
        wv = wb_v[ws.title]
        state = ws.sheet_state
        def val(sheet, ref):
            c = wb_v[sheet][ref].value
            if c is None:
                f = wb_f[sheet][ref].value
                if isinstance(f, str) and f.startswith("="):
                    return evaluate(f, sheet)
            return c
        def evaluate(f, sheet):
            m = re.fullmatch(r"=ROUND\(([A-Z]+\d+)\*(\w+)!\$?([A-Z]+)\$?(\d+),(\d+)\)", f.replace(" ", ""))
            if m:
                a = val(sheet, m.group(1)); b = val(m.group(2), m.group(3) + m.group(4))
                try:
                    return round(float(a) * float(b), int(m.group(5)))
                except Exception:
                    return None
            return f
        rows = list(ws.iter_rows())
        hi = next((i for i, r in enumerate(rows) if sum(c.value is not None for c in r) >= 2), 0)
        header = [c.value for c in rows[hi]] if rows else []
        for r in rows[hi + 1:]:
            vals = [val(ws.title, c.coordinate) for c in r]
            if not any(v is not None for v in vals):
                continue
            pairs = [f"{h}: {v}" for h, v in zip(header, vals) if v is not None and h is not None]
            text = "; ".join(pairs) if pairs else " ".join(str(v) for v in vals if v is not None)
            out.append((f"sheet {ws.title}" + ("" if state == "visible" else f" ({state})"), text, state))
    return out


def read_csv(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    delim = ";" if text.count(";") > text.count(",") else ","
    return list(csv.DictReader(io.StringIO(text), delimiter=delim))


def find_passwords(data_dir):
    pw = []
    for p in glob.glob(f"{data_dir}/documents/**/*.csv", recursive=True):
        try:
            for row in read_csv(p):
                pw += PASSWORD_RE.findall(" ".join(str(v) for v in row.values()))
        except Exception:
            pass
    return pw


WITHDRAWN_RE = re.compile(r"Circular LS/CL/(\d{4})/(\d+)\b[^.]*? is withdrawn with effect from (\d{1,2} \w+ \d{4})")
STARTS_RE = re.compile(r"With effect from (\d{1,2} \w+ \d{4})")


def iso_date(s):
    return dt.datetime.strptime(s, "%d %B %Y").date().isoformat()


def label_withdrawn(chunks):
    """Manual 2.3: a withdrawn circular has no effect from the date of withdrawal. When one circular says it withdraws
    another, label the withdrawn one with its status, its dates (effective_to is the first day without effect) and the
    file that withdrew it."""
    circulars = [c for c in chunks if c["doc_type"] == "circular"]
    for by in circulars:
        for year, num, day in WITHDRAWN_RE.findall(by["text"]):
            for c in circulars:
                if f"Circular_LS-CL-{year}-{num}" in c["file"] and c is not by:
                    start = STARTS_RE.search(c["text"])
                    c.update(status="withdrawn", effective_from=iso_date(start.group(1)) if start else None,
                             effective_to=iso_date(day), withdrawn_by=by["file"])


EXCLUDES_RE = re.compile(r"\b[A-Z]\d{1,2}A? ([A-Z][^.]*?) (?:is|are) not covered by this add-on\.")
ADDON_HEAD_RE = re.compile(r"\s*([A-Z][a-z]+(?: [A-Z][a-z]+)*) add-on \(code [A-Z]+\)\s*$")
RUPEES_RE = re.compile(r"(?:₹|\bRs\.?)\s*([\d,]*\d)")
LOWER = ("manual", "sop", "guidelines", "faq", "brochure", "bulletin")     # Manual 2.1: the wording prevails over these


def label_addons(chunks):
    """Put each add-on clause under its own cover. In the PDF a cover's heading ends up on the clause before it."""
    file = name = None
    for c in chunks:
        if c["doc_type"] != "addon_wording":
            continue
        if c["file"] != file:
            file, name = c["file"], None
        head = ADDON_HEAD_RE.search(c["text"])
        if head:
            c["text"] = c["text"][:head.start()]
        if name:
            c["addon"] = name
            c["text"] = f"{name} add-on: {c['text']}"
            out = EXCLUDES_RE.search(c["text"])
            if out:
                c["excludes"] = [x.lower() for x in re.split(r", | and ", out.group(1))]
        if head:
            name = head.group(1)


REPLACES_RE = re.compile(r"With effect from (\d{1,2} \w+ \d{4}),([^.]*)\. This replaces the limit in (SOP|Motor Claims Manual) section (\d+(?:\.\d+)?)"
                         r"(?: for (\w+) claims)?")


ENDORSED_RE = re.compile(r"(\d{1,2} [A-Z][a-z]+ \d{4}) (Approved|Proposed|Withdrawn on (\d{1,2} [A-Z][a-z]+ \d{4}))")
POLICIES_FROM_RE = re.compile(r"policies that start on or after (\d{1,2} \w+ \d{4})")


def label_start_dates(chunks):
    """An endorsement counts only when Approved, and from its effective date; a proposed one never does (Manual, Annexure C).
    A rate card addendum counts only for policies that start on or after its date."""
    for c in chunks:
        if "endorsement E-" in c["locator"]:
            m = ENDORSED_RE.search(c["text"])
            if m and m.group(3):
                c.update(status="withdrawn", effective_from=iso_date(m.group(1)), effective_to=iso_date(m.group(3)))
            elif m:
                c.update(applies_from=iso_date(m.group(1)), status="in_force" if m.group(2) == "Approved" else "proposed")
        elif c["doc_type"] == "addendum":
            m = POLICIES_FROM_RE.search(c["text"])
            if m:
                c["applies_from"] = iso_date(m.group(1))


def rule_words(text):
    return {w for w in re.findall(r"[a-z]{5,}", text.lower())} - {"claim", "claims", "lanesure", "limit", "section", "every", "above", "within"}


def label_replaced(chunks):
    """Manual 2.2 and 2.3: a circular in force changes an earlier limit for the claims it names. When one says it replaces the
    limit of a section, keep the old and new amounts, the start date and the claims it names, and mark every rule that still
    prints the old amount on the same subject (the same limit is repeated in several documents)."""
    amounts = lambda t: {int(a.replace(",", "")) for a in RUPEES_RE.findall(t)}
    in_force = [c for c in chunks if c["status"] == "in_force" and c["insurer"] == "LaneSure"]
    for by in in_force:
        m = REPLACES_RE.search(by["text"]) if by["doc_type"] == "circular" else None
        if not m:
            continue
        day, rule, book, section, scope = m.groups()
        old = [c for c in in_force if c["doc_type"] == {"SOP": "sop"}.get(book, "manual") and c["locator"] == f"section {section}"]
        before = set().union(*(amounts(c["text"]) for c in old)) - amounts(rule)
        if not before or not amounts(rule):
            continue
        by["replaces"] = {"from": iso_date(day), "old": sorted(before), "new": sorted(amounts(rule)), "scope": scope,
                          "where": f"{book} section {section}"}
        for c in in_force:
            if c is not by and c["doc_type"] in ("wording",) + LOWER and before & amounts(c["text"]) \
                    and (c in old or len(rule_words(rule) & rule_words(c["text"])) >= 3):
                c["replaced_by"] = {"file": by["file"], "from": iso_date(day), "scope": scope}


def label_no_effect(chunks):
    """Manual 2.1: where the manual, SOP, FAQ, brochure or a bulletin differs from the governing wording, the wording
    prevails. So a rupee limit that one of them puts on an add-on cover counts only if the cover's own clauses, or a
    policy clause they refer to, state it too."""
    amounts = lambda t: {a.replace(",", "") for a in RUPEES_RE.findall(t)}
    in_force = [c for c in chunks if c["status"] == "in_force" and c["insurer"] == "LaneSure"]
    covers = {}
    for c in in_force:
        if c.get("addon"):
            cover = covers.setdefault(c["addon"], {"wording": c["file"], "stated": set()})
            refers = {"clause " + x for x in re.findall(r"\b[A-Z]\d{1,2}A?\b", c["text"])}
            cover["stated"] |= amounts(c["text"]).union(*(amounts(w["text"]) for w in in_force
                                                          if w["doc_type"] == "wording" and w["locator"] in refers))
    for c in in_force:
        if c.get("addon"):
            c["rupee_limit"] = bool(covers[c["addon"]]["stated"])
        if c["doc_type"] not in LOWER:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", c["text"]):
            for cover, w in covers.items():
                # a longer "sentence" is a flattened table, where the amount can belong to another row
                if len(sentence.split()) <= 40 and cover.lower() in sentence.lower() and amounts(sentence) - w["stated"]:
                    c["no_effect"] = {"cover": cover, "wording": w["wording"], "says": re.sub(r"^\d+\.\d+\s+", "", sentence)}


def load_chunks(data_dir):
    docs_dir = os.path.join(data_dir, "documents")
    chunks, report = [], []
    passwords = None
    for path in sorted(glob.glob(f"{docs_dir}/**/*", recursive=True)):
        if os.path.isdir(path):
            continue
        rel = os.path.relpath(path, docs_dir).replace("\\", "/")
        name = os.path.basename(path)
        meta = meta_for(rel)
        low = name.lower()

        def add(loc, text, **extra):
            text = " ".join(str(text).replace(FOOTER, "").split())
            if text:
                chunks.append({"file": name, "locator": loc, "text": text, **meta, **extra})
        try:
            if low.endswith(".pdf"):
                media = media_text(path)
                reader = PdfReader(path, strict=False)
                if reader.is_encrypted:
                    passwords = passwords if passwords is not None else find_passwords(data_dir)
                    if not any(reader.decrypt(p) for p in passwords):
                        report.append((name, "protected, no password")); continue
                pages = [(p.extract_text() or "") for p in reader.pages]
                has_images = any(len(p.images) for p in reader.pages)
                if media and ("_scanned" in low or not "".join(pages).strip() or has_images):
                    # A scan: the image is the document. Its embedded text layer can be wrong (circular 44).
                    if media.get("readable", True):
                        whole = "\n".join(pages) + "\n" + media["text"] if not ("_scanned" in low or not "".join(pages).strip()) else media["text"]
                        for loc, t in (split_clauses(whole) if meta["doc_type"] in ("wording", "manual") else [("page 1", whole)]):
                            add(loc, t, source_kind="scan")
                    else:
                        add("page 1", "UNREADABLE DOCUMENT. " + media["text"], status="unreadable", source_kind="scan")
                    report.append((name, "scan via cache")); continue
                text = "\n".join(pages)
                if not text.strip():
                    report.append((name, "no text and no OCR cache: skipped")); continue
                if meta["doc_type"] in ("wording", "manual", "addon_wording", "grievance_policy", "guidelines"):
                    for loc, t in split_clauses(text):
                        add(loc, t, source_kind="text_pdf")
                elif meta["doc_type"] == "siu":
                    for block in re.split(r"(?=CL-26-\d{7}\s)", text):
                        cl = re.match(r"(CL-26-\d{7})", block)
                        add(cl.group(1) if cl else "page 1", block, source_kind="protected_pdf")
                else:
                    for n, t in enumerate(pages, 1):
                        add(f"paragraph {n}" if meta["doc_type"] == "circular" else f"page {n}", t, source_kind="text_pdf")
            elif low.endswith(".md"):
                text = open(path, encoding="utf-8", errors="replace").read()
                if meta["doc_type"] == "bulletin":
                    add("bulletin", text, source_kind="markdown", date=re.search(r"\d{4}-\d{2}-\d{2}", name).group(0))
                else:
                    for i, para in enumerate([p for p in re.split(r"\n\s*\n", text) if p.strip()], 1):
                        add(f"para {i}", para, source_kind="markdown")
            elif low.endswith(".docx"):
                paras = docx_text(path)
                sec = "section 0"
                buf = []
                for p in paras:
                    m = re.match(r"^(\d{1,2})\.\s", p)
                    if m:
                        if buf:
                            add(sec, " ".join(buf), source_kind="word")
                        sec, buf = f"section {m.group(1)}", [p]
                    else:
                        buf.append(p)
                if buf:
                    add(sec, " ".join(buf), source_kind="word")
            elif low.endswith(".xlsx"):
                for loc, text, state in xlsx_rows(path):
                    st = "superseded" if "superseded" in loc.lower() else meta["status"]
                    add(loc, text, source_kind="spreadsheet", status=st)
            elif low.endswith(".csv"):
                for i, row in enumerate(read_csv(path), 1):
                    if "password" in " ".join(map(str, row.values())).lower():
                        continue   # never index a credential
                    add(f"row {i}", "; ".join(f"{k}: {v}" for k, v in row.items()), source_kind="csv")
            elif low.endswith(MEDIA_EXT):
                media = media_text(path)
                if not media:
                    report.append((name, "no OCR/transcript cache: skipped")); continue
                kind = "audio" if low.endswith((".wav", ".mp3")) else "image"
                add("transcript" if kind == "audio" else "image", media["text"], source_kind=kind)
            else:
                continue
            report.append((name, "ok"))
        except Exception as e:  # a damaged file must not stop the service
            chunks.append({"file": name, "locator": "whole file", "text": f"UNREADABLE DOCUMENT ({type(e).__name__}).",
                           **meta, "status": "unreadable", "source_kind": "damaged"})
            report.append((name, f"unreadable: {type(e).__name__}"))
    label_withdrawn(chunks)
    label_addons(chunks)
    label_no_effect(chunks)
    label_replaced(chunks)
    label_start_dates(chunks)
    return chunks, report


if __name__ == "__main__":
    import sys
    c, r = load_chunks(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "data"))
    for name, status in r:
        print(f"{status:40s} {name}")
    print(len(c), "chunks")
