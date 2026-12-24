"""Draws the pictures in docs/: architecture.svg (the whole design), future_architecture.svg (what is planned) and
rag_1.svg to rag_4.svg (one real question, stage by stage; stage 2 comes before the RAG). Run: python tools/draw_architecture.py"""
import os

DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs")
INK, NAVY, LINE = "#172033", "#12264a", "#4a5870"
BLUE, VIOLET, GREEN, TEAL, RED, AMBER = "#2563d9", "#6d47cf", "#1f8a4c", "#0e7c86", "#c93a3a", "#b97700"
PALE = {BLUE: "#eef4ff", VIOLET: "#f4f0ff", GREEN: "#ecf8f0", TEAL: "#e9f7f8", RED: "#fff0f0", AMBER: "#fff7e6"}
out = []


def text(x, y, s, size=21, weight=400, fill=INK, anchor="start"):
    out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{s}</text>')


def panel(x, y, w, h, fill, stroke):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="18" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')


def card(x, y, w, h, color, title, lines, num=None, step=29):
    """A white card with a coloured top edge, an optional step number, a title and a few lines."""
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#fff" stroke="{color}" stroke-opacity=".45" stroke-width="1.5" filter="url(#s)"/>'
               f'<path d="M{x} {y + 12}a12 12 0 0 1 12 -12h{w - 24}a12 12 0 0 1 12 12z" fill="{color}"/>')
    tx = x + 18
    if num:
        out.append(f'<circle cx="{x + 34}" cy="{y + 42}" r="17" fill="{color}"/>')
        text(x + 34, y + 49, num, 20, 700, "#fff", "middle")
        tx = x + 60
    head = title.split("\n")   # a long title takes two lines and moves the text down
    for i, line in enumerate(head):
        text(tx, y + 50 + i * 27, line, 24, 700)
    for i, line in enumerate(lines):
        text(x + 18, y + 86 + (len(head) - 1) * 27 + i * step, line)


def arrow(points, color=LINE, dash=False):
    d = "M" + " L".join(f"{a} {b}" for a, b in points)
    style = ' stroke-dasharray="10 7"' if dash else ""
    out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="3" stroke-linejoin="round" marker-end="url(#{"b" if dash else "a"})"{style}/>')


def lane(y, h, color, name, share):
    panel(800, y, 836, h, PALE[color], color)
    text(820, y + 32, name, 22, 700, color)
    text(1616, y + 32, share, 20, 400, INK, "end")


def save(name, title, height=1080):
    """Write the picture drawn so far to docs/ and start an empty one."""
    heads = "".join(f'<marker id="{i}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="{c}"/></marker>' for i, c in (("a", LINE), ("b", BLUE)))
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 ' + f'{height}" width="1920" height="{height}" ' + 'font-family="Inter, \'Segoe UI\', Arial, sans-serif">'
           f'<title>{title}</title><defs>{heads}'
           '<filter id="s" x="-5%" y="-5%" width="110%" height="115%"><feDropShadow dx="0" dy="2" stdDeviation="3" flood-color="#172033" flood-opacity=".14"/></filter></defs>\n'
           + "\n".join(out) + "\n</svg>\n")
    with open(os.path.join(DOCS, name), "w", encoding="utf-8", newline="\n") as f:
        f.write(svg)
    out.clear()


# ---------------------------------------------------------------- picture 1: what is built
out.append(f'<rect width="1920" height="100%" fill="#fff"/><rect width="1920" height="78" fill="{NAVY}"/>')
text(40, 51, "LaneSure claims assistant: the whole architecture", 34, 700, "#fff")
text(1880, 50, "Follow the numbers 1 to 10", 22, 400, "#cfdcf5", "end")

# Part A: the documents
panel(20, 98, 1880, 236, PALE[BLUE], "#bcd0f7")
text(40, 132, "PART A.  Before any question: read and label the documents", 23, 700, BLUE)
card(40, 150, 390, 166, BLUE, "Ingestion", ["107 files: PDF, scan, photo, audio,", "Word, Excel, CSV and text.", "Each type is read in its own way"], "1")
card(476, 150, 350, 166, BLUE, "Chunking", ["Split into 722 small pieces:", "one clause, manual section,", "circular page or table row"], "2")
card(872, 150, 610, 166, BLUE, "Labels on each chunk (metadata)", ["File and clause, type of document, version, dates, insurer", "In force, withdrawn, replaced or draft", "Who may see it"], "3")
card(1528, 150, 352, 166, BLUE, "Search index", ["All labelled chunks,", "ready to be searched"], "4")
for a, b in ((430, 472), (826, 868), (1482, 1524)):
    arrow([(a, 236), (b, 236)])

# Part B: a question
panel(20, 372, 1880, 690, "#f7f8fa", "#d3d8e2")
text(40, 408, "PART B.  When someone asks a question", 23, 700, NAVY)
card(40, 540, 224, 178, NAVY, "Web page", ["Log in first.", "The login sets the", "ID and the role"])
card(40, 760, 224, 178, NAVY, "POST /ask", ["Open to the scoring", "tool, which sends", "the ID and role"])
card(304, 616, 232, 246, RED, "User access\ncheck", ["May this person ask", "this? Fixed rules", "check the role and", "who owns the claim.", "No AI"], "5")
card(304, 914, 232, 134, RED, "Decline", ["Others' claims, legal", "advice, approvals"], step=28)
card(580, 616, 180, 333, AMBER, "Router", ["Claims, counts,", "amounts and", "garages go to", "code.", "Document", "questions go to", "search.", "Fixed rules", "decide, not AI"], "6")
arrow([(264, 629), (284, 629), (284, 700), (300, 700)])
arrow([(264, 849), (284, 849), (284, 780), (300, 780)])
arrow([(536, 740), (576, 740)])
text(558, 728, "yes", 19, 700, INK, "middle")
arrow([(420, 862), (420, 910)])
text(434, 894, "no", 19, 700)

lane(420, 288, VIOLET, "A rule in the documents: uses AI", "16 of 53 test questions")
card(820, 472, 262, 220, VIOLET, "Retrieval", ["Only rules in force that", "this role may see.", "Everyday words added.", "BM25 word search"], "7")
card(1108, 472, 254, 220, VIOLET, "Ranking", ["Match score × weight", "of document: policy", "first, FAQ far lower.", "Linked clauses added"], "8")
card(1388, 472, 228, 220, VIOLET, "AI writes", ["Free models only:", "1. Groq", "2. Gemini Flash-Lite", "3. OpenRouter"], "9")
arrow([(1082, 582), (1104, 582)])
arrow([(1362, 582), (1384, 582)])
arrow([(1704, 316), (1704, 353), (951, 353), (951, 416)], BLUE, True)
lane(724, 156, GREEN, "A claim, a policy or a count: no AI", "20 of 53")
text(820, 792, "<tspan font-weight=\"700\">SQLite database, opened read-only.</tspan> Fixed SELECT queries only:", 21)
text(820, 822, "the AI never writes a query. A customer sees only their own claims.", 21)
text(820, 852, "Amounts are calculated in code.", 21)
lane(896, 152, TEAL, "Garage status, scan, chat or call: no AI", "12 of 53")
text(820, 964, "<tspan font-weight=\"700\">Records in files, read by fixed code:</tspan> garage lists and bulletins,", 21)
text(820, 994, "a handwritten field note, a chat screenshot, a recorded call.", 21)
for y in (582, 800, 970):
    arrow([(760, 740), (779, 740), (779, y), (796, y)])
    arrow([(1636, y), (1652, y), (1652, 740), (1668, 740)])
card(1672, 640, 212, 200, RED, "Final check", ["Phone, email and", "ID numbers are", "hidden by role."], "10")
arrow([(1778, 840), (1778, 896)])
out.append(f'<rect x="1672" y="900" width="212" height="110" rx="12" fill="{NAVY}" filter="url(#s)"/>')
text(1778, 948, "Answer", 27, 700, "#fff", "middle")
text(1778, 982, "with its sources", 21, 400, "#dbe6fb", "middle")
# Part C: the same steps as nodes of the LangGraph graph (the edges are in app/agent.py, _build)
TOP, MID = 1082, 1212
panel(20, TOP, 1880, 250, "#f7f8fa", "#d3d8e2")
text(40, TOP + 36, "PART C.  Steps 5 to 10 in the code: the LangGraph flow, from start to end", 23, 700, NAVY)


def node(x, y, w, color, name, does, kind="node"):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="64" rx="12" fill="{PALE[color]}" stroke="{color}" stroke-width="2"/>')
    text(x + w / 2, y + 27, f'{name} <tspan font-size="19" font-weight="400">({kind})</tspan>', 22, 700, color, "middle")
    text(x + w / 2, y + 52, does, 19, 400, INK, "middle")


for x, name in ((40, "START"), (1770, "END")):
    out.append(f'<rect x="{x}" y="{MID - 24}" width="110" height="48" rx="24" fill="{NAVY}"/>')
    text(x + 55, MID + 8, name, 21, 700, "#fff", "middle")
node(200, MID - 32, 270, RED, "guard", "Step 5: user access check")
node(570, MID - 32, 220, AMBER, "route", "Step 6: router")
node(900, MID - 72, 410, VIOLET, "rag", "Steps 7, 8: search, rank. Step 9: AI writes", "node, the only one with AI")
node(900, MID + 8, 410, GREEN, "tool", "Claims, counts, amounts, garages: no AI")
node(1420, MID - 32, 270, RED, "finalize", "Step 10: final check")
arrow([(150, MID), (196, MID)])
arrow([(470, MID), (566, MID)])
text(516, MID - 12, "allowed", 19, 700, INK, "middle")
for y in (MID - 40, MID + 40):
    arrow([(790, MID), (845, MID), (845, y), (896, y)])
    arrow([(1310, y), (1365, y), (1365, MID), (1416, MID)])
arrow([(1690, MID), (1766, MID)])
arrow([(335, MID + 32), (335, MID + 98), (1555, MID + 98), (1555, MID + 36)])
text(351, MID + 88, "declined: no search, no AI", 19, 700)
save("architecture.svg", "LaneSure claims assistant: the whole architecture", TOP + 268)

# ---------------------------------------------------------------- picture 2: today and planned
# A line that starts with "- " is a new point; the others continue the point above.
APP = [
    (BLUE, "Ways to ask",
     ["- Web page, by typing or by voice", "- POST /ask, for other programs"],
     ["- WhatsApp and phone calls", "- The same rules and checks on each"]),
    (RED, "Sign-in and limits",
     ["- Demo username and password (web page)", "- /ask trusts the role that it is sent", "- No limit on use"],
     ["- Staff: company sign-in (SSO)", "- Customers: one-time code (OTP)", "- Limits per user and IP, abuse checks"]),
    (AMBER, "Memory",
     ["- Up to 500 AI answers and the last claim,", "in the running app; lost at a restart", "- No expiry time (TTL)"],
     ["- Shared cache for AI answers", "- Conversation store", "- An expiry time (TTL) on both"]),
    (TEAL, "Testing and watching it run",
     ["- 20 search questions, run by hand", "- Model, time and tokens kept per AI", "answer; a script prints a report"],
     ["- A larger search test on every change", "- Dashboard and alerts", "- Audit log: who asked, what was shown"]),
]
RAG = [
    (GREEN, "1  Ingestion",
     ["- Each file type has its", "own reader", "- A new scan or recording", "needs a manual step"],
     ["- New scans are read", "automatically", "- Unclear pages go to a", "person to check"]),
    (GREEN, "2, 3  Chunks and labels",
     ["- One rule per chunk, with", "dates, status and access", "- Any changed file", "rebuilds the whole index"],
     ["- Rebuild only the files", "that changed", "- A person approves new", "labels before use"]),
    (VIOLET, "7  Retrieval",
     ["- Keywords, and a table of", "everyday words", "- Right clause found for", "34 of 40 new wordings"],
     ["- Add search by meaning,", "if a larger test shows", "that it helps (a small", "model did not, reliably)"]),
    (VIOLET, "8  Ranking",
     ["- Fixed rules: policy", "above FAQ, best 10 kept", "- Clauses they refer to", "are added"],
     ["- A reranking model for", "the final order", "- Kept only if it beats", "the fixed rules"]),
    (AMBER, "9  AI writes",
     ["- Free AI models take", "turns, with backups", "- Daily limits; if none", "replies, quote the clause"],
     ["- A model with a", "guaranteed limit, for", "real customers", "- Free ones as backup"]),
    (RED, "9, 10  Answer checks",
     ["- Replaced limits are", "caught; sources are real", "- Not every number is", "compared with its source"],
     ["- Compare every number", "and clause with its", "source", "- No match: do not show it"]),
]


def points(x, y, lines, step=27):
    for i, line in enumerate(lines):
        if line.startswith("- "):
            out.append(f'<circle cx="{x + 5}" cy="{y + i * step - 7}" r="4" fill="{INK}"/>')
        text(x + 18, y + i * step, line.removeprefix("- "), 20)


def row(top, height, title, areas, w, lines):
    """One panel: each area shows what is built (solid) above what is planned (dashed)."""
    panel(20, top, 1880, height, "#f7f8fa", "#d3d8e2")
    text(36, top + 31, title, 21, 700, NAVY)
    box = 56 + lines * 27
    gap = (1848 - w * len(areas)) / (len(areas) - 1)
    for n, (color, name, today, planned) in enumerate(areas):
        x = round(36 + n * (w + gap))
        y = top + 78
        text(x + 2, y - 11, name, 23, 700, color)
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{box}" rx="10" fill="#fff" stroke="{color}" stroke-width="2" filter="url(#s)"/>')
        text(x + 14, y + 29, "Today", 20, 700)
        points(x + 14, y + 58, today)
        below = y + box + 30
        out.append(f'<rect x="{x}" y="{below}" width="{w}" height="{box}" rx="10" fill="{PALE[color]}" stroke="{color}" stroke-width="3" stroke-dasharray="11 8"/>')
        text(x + 14, below + 29, "Planned", 20, 700, color)
        points(x + 14, below + 58, planned)
        arrow([(x + w / 2, y + box), (x + w / 2, below - 3)])


out.append(f'<rect width="1920" height="1080" fill="#fff"/><rect width="1920" height="78" fill="{NAVY}"/>')
text(40, 51, "LaneSure claims assistant: today and next", 34, 700, "#fff")
text(1880, 50, "Solid = built today.  Dashed = planned, not built", 22, 400, "#cfdcf5", "end")
row(92, 402, "AROUND THE ASSISTANT", APP, 447, 3)
row(508, 456, "INSIDE THE RAG  (numbers as in the architecture picture)", RAG, 292, 4)
out.append(f'<rect x="20" y="978" width="1880" height="86" rx="18" fill="{NAVY}"/>')
text(40, 1012, "WHAT STAYS THE SAME", 20, 700, "#9fc0ff")
text(40, 1046, "Amounts come from code, not AI.  The database is read-only.  Answers name their source.  "
     "Personal data is hidden by role.  Customers see only their own claims.", 22, 400, "#fff")
save("future_architecture.svg", "LaneSure claims assistant: what is built today and what is planned")

# ---------------------------------------------------------------- pictures 3 to 6: one question, stage by stage
QUESTION = "\u201cWill my claim be paid if I was drunk while driving?\u201d"


def stage(number, part, title, steps, y=104):
    """One stage as a row of steps. Each step: number, name, what it does, what does it, what goes in, what comes out."""
    out.append(f'<rect width="1920" height="100%" fill="#fff"/><rect width="1920" height="78" fill="{NAVY}"/>')
    text(40, 51, f"Stage {number} of 4 ({part}): {title}", 32, 700, "#fff")
    text(1880, 50, f"Example: {QUESTION}", 21, 400, "#cfdcf5", "end")
    w = (1880 - 36 * (len(steps) - 1)) / len(steps)
    blocks = [("Uses", 2), ("Goes in", 3), ("Comes out", 4)]
    does = max(len(s[3]) for s in steps)
    h = 84 + does * 27 + sum(46 + n * 27 for _, n in blocks) + 12
    for n, (num, color, name_, what, *rest) in enumerate(steps):
        x = 20 + n * (w + 36)
        card(x, y, w, h, color, name_, [], num)
        for i, line in enumerate(what):
            text(x + 18, y + 90 + i * 27, line, 20)
        top = y + 84 + does * 27
        for (label, room), lines in zip(blocks, rest):
            size = 38 + room * 27
            fill = PALE[color] if label == "Comes out" else "#f4f6f9"
            out.append(f'<rect x="{x + 10}" y="{top}" width="{w - 20}" height="{size}" rx="8" fill="{fill}"/>')
            text(x + 20, top + 25, label, 18, 700, color if label == "Comes out" else LINE)
            for i, line in enumerate(lines):
                text(x + 20, top + 52 + i * 27, line, 20, 600 if label == "Comes out" else 400)
            top += size + 8
        if n:
            arrow([(x - 36, y + 48), (x - 4, y + 48)])
    return y + h


bottom = stage(1, "RAG, preparation", "from files to labelled chunks", [
    ("1", BLUE, "Ingestion", ["Each type of file has its own", "reader. Scans and audio were read", "once, and their text is kept."],
     ["pypdf (PDF), openpyxl (Excel),", "Whisper (audio, read in advance)"],
     ["02_Policy_Wording_", "Private_Car_v3.pdf"], ["The plain text of the policy"]),
    ("2", BLUE, "Chunking", ["The text is cut at each clause or", "section number, so one chunk", "holds one rule."],
     ["Fixed patterns (regular", "expressions), no AI"],
     ["The plain text of the policy"], ["Clause E2: \u201cLoss or damage", "while the driver is under the", "influence of alcohol or drugs.\u201d"]),
    ("3", BLUE, "Labels (metadata)", ["Each chunk gets labels, from the", "file\u2019s name, its folder and", "its text."],
     ["Fixed rules, no AI"],
     ["Clause E2"], ["Type: policy wording, v3", "Status: in force", "From: 1 April 2025", "Who may see it: everyone"]),
    ("4", BLUE, "Search index", ["All chunks and labels are kept", "together. They are built again", "when a file is changed."],
     ["One Python file, index.pkl.", "No vector database"],
     ["Labelled chunks from", "every file"], ["722 chunks from 107 files"]),
])
save("rag_1.svg", "Stage 1 (RAG, preparation): from files to labelled chunks", bottom + 24)

bottom = stage(2, "before RAG", "user access check and routing", [
    ("5", RED, "User access check", ["Checks who is asking and what they ask for, before anything is searched."],
     ["Fixed rules in a LangGraph step (guard), no AI"],
     [QUESTION, "Asked by customer CU-11738"],
     ["Allowed: it names nobody else\u2019s claim, and does not ask to approve", "or change one"]),
    ("6", AMBER, "Router", ["Decides what kind of question it is, and picks the way to answer it."],
     ["Fixed rules in a LangGraph step (route), no AI"],
     ["The allowed question"],
     ["A question about a rule in the documents: it goes to the RAG.", "It has no claim, policy or garage number, and does not ask for a count"]),
])
w = (1880 - 72) / 3
for n, (color, tip, lines) in enumerate([
        (RED, 321, ["Not allowed: a polite refusal, with the reason and the", "rule behind it. No RAG and no AI."]),
        (GREEN, 1110, ["A claim, a count or a garage: fixed code reads the", "database or the records. No RAG and no AI."]),
        (VIOLET, 1598, ["A rule in the documents: the RAG answers, in stages", "3 and 4. The example goes this way."])]):
    x = 20 + n * (w + 36)
    here = color == VIOLET
    out.append(f'<rect x="{x}" y="{bottom + 44}" width="{w}" height="84" rx="12" fill="{PALE[color] if here else "#fff"}" stroke="{color}" stroke-width="{3 if here else 2.5}"{"" if here else ' stroke-dasharray="9 7"'}/>')
    for i, line in enumerate(lines):
        text(x + 18, bottom + 78 + i * 29, line, 20, 700 if here else 400)
    arrow([(tip, bottom), (tip, bottom + 40)])
save("rag_2.svg", "Stage 2 (before RAG): user access check and routing", bottom + 150)

bottom = stage(3, "RAG, answering", "find the right clauses", [
    ("7a", VIOLET, "Allowed rules", ["Keeps rules in force that this", "role may see, and only the", "customer\u2019s own policy version."],
     ["The labels from step 3, and the", "policy\u2019s start date"], ["722 chunks. Role: customer", "Date: 18 December 2026", "Policy began 6 January 2026"], ["429 chunks to search", "Policy wording: only v3"]),
    ("7b", VIOLET, "Everyday words", ["Adds the words the papers", "print. Drops small words", "such as \u201ci\u201d and \u201cwas\u201d."],
     ["Our own word table,", "words.py. No AI"], ["\u201cdrunk\u201d"], ["Words added:", "influence, alcohol, driver"]),
    ("7c", VIOLET, "Word search", ["Scores each chunk by the", "words it shares. Rare words", "count for more."],
     ["BM25, from the", "rank-bm25 library"], ["claim, paid, drunk, while,", "driving, influence,", "alcohol, driver"], ["Clause E2 scores 22.88,", "the highest of all"]),
    ("8a", VIOLET, "Weight", ["Score \u00d7 weight of the type of", "paper. The best 10 are kept."],
     ["Fixed weights: policy 1.3,", "manual 1.2, FAQ 0.6"], ["Clause E2: 22.88"], ["22.88 \u00d7 1.3 = 29.7", "Clause E2 is number 1"]),
    ("8b", VIOLET, "Linked clauses", ["Adds the clauses next to the", "best three, and any rule or", "term they refer to."],
     ["Fixed rules, no AI"], ["The best 10 chunks"], ["4 clauses are added:", "E3, F5, G1 and D1", "14 chunks go to the AI", "(20 at most)"]),
], 190)
panel(20, 96, 1880, 78, PALE[VIOLET], VIOLET)
SAVED = ["<tspan font-weight=\"700\">First, a saved answer?</tspan> The RAG first looks for an answer already given to the same person, in the same role, for the same question.",
         "If there is one, it is shown at once, with no search and no AI. Here the question is asked for the first time, so the search starts."]
for i, line in enumerate(SAVED):
    text(40, 128 + i * 30, line, 20)
top = bottom + 24
panel(20, top, 1880, 262, "#f7f8fa", "#d3d8e2")
text(40, top + 36, "What the search found", 22, 700, NAVY)
text(1880, top + 36, "The best four of the 429 chunks. E2, F6 and E1 are from policy wording v3", 19, 400, LINE, "end")
for i, (clause, says, score, total) in enumerate([
        ("Clause E2", "Loss or damage while the driver is under the influence of alcohol or drugs", "22.88 \u00d7 1.3", 29.7),
        ("Clause F6", "Documents needed are the claim form, the driving licence of the driver \u2026", "9.86 \u00d7 1.3", 12.8),
        ("Clause E1", "Driven by a person who does not hold a valid driving licence", "9.30 \u00d7 1.3", 12.1),
        ("Manual 14.3", "Update the customer at the interval in SOP section 6 while a claim is open \u2026", "6.20 \u00d7 1.2", 7.4)]):
    y = top + 74 + i * 36
    bold = 700 if i == 0 else 400
    text(40, y, clause, 20, 700)
    text(172, y, says, 20, bold)
    text(1086, y, score, 20, bold, INK, "end")
    out.append(f'<rect x="1100" y="{y - 17}" width="{total * 24:.0f}" height="22" rx="4" fill="{VIOLET if i == 0 else "#b9a9e6"}"/>')
    text(1110 + total * 24, y, total, 20, 700)
text(40, top + 234, "Without step 7b, clause E2 was only number 13, and clause G2, about the bonus, came first.", 20, 700, VIOLET)
save("rag_3.svg", "Stage 3 (RAG, answering): find the right clauses", top + 286)

bottom = stage(4, "RAG, answering", "write the answer and check it", [
    ("9a", VIOLET, "Build the message", ["Puts the question, the rules", "for answering and the chunks", "into one message. Orders to an", "AI inside a paper are removed."],
     ["Fixed code"], ["The question", "14 numbered chunks"], ["One message: \u201cAnswer ONLY", "from the numbered", "excerpts \u2026\u201d"]),
    ("9b", VIOLET, "Free AI model", ["The first model that replies", "is used. A slow or full one is", "passed over: 8 s for each,", "45 s in all."],
     ["Groq, then Gemini, then", "OpenRouter"], ["The message"], ["Three things: the answer, a", "short value, and the numbers", "of the chunks it used"]),
    ("9c", VIOLET, "Check the reply", ["Is it complete? Does it use a", "limit that a circular has", "replaced? If so, the next", "model is asked."],
     ["The labels from step 3"], ["The AI\u2019s reply"], ["Accepted"]),
    ("9d", VIOLET, "Name the sources", ["Turns chunk numbers into file", "names and clauses, so a source", "is always a real one."],
     ["Fixed code"], ["The chunk numbers"], ["1 source: clause E2 of", "02_Policy_Wording_", "Private_Car_v3.pdf"]),
    ("10", RED, "Final check", ["Hides phone numbers, emails", "and ID numbers, by role. Every", "answer passes here, with or", "without RAG."],
     ["Fixed rules, no AI"], ["The answer and sources"], ["Nothing to hide here"]),
])
top = bottom + 24
out.append(f'<rect x="20" y="{top}" width="1880" height="112" rx="18" fill="{NAVY}"/>')
text(44, top + 36, "THE ANSWER ON THE LIVE SITE", 19, 700, "#9fc0ff")
text(44, top + 80, "no", 34, 700, "#fff")
text(116, top + 78, "Your claim will not be paid because clause E2 states there is \u201cLoss or damage while the driver is under the influence of alcohol or drugs.\u201d Wording v3 applies \u2026", 22, 400, "#fff")
save("rag_4.svg", "Stage 4 (RAG, answering): write the answer and check it", top + 136)
