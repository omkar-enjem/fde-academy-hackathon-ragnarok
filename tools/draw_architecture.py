"""Draws docs/architecture.svg, the picture of the whole design. Run: python tools/draw_architecture.py"""
import os

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "architecture.svg")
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
    text(tx, y + 50, title, 24, 700)
    for i, line in enumerate(lines):
        text(x + 18, y + 86 + i * step, line)


def arrow(points, color=LINE, dash=False):
    d = "M" + " L".join(f"{a} {b}" for a, b in points)
    style = ' stroke-dasharray="10 7"' if dash else ""
    out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="3" stroke-linejoin="round" marker-end="url(#{"b" if dash else "a"})"{style}/>')


def lane(y, h, color, name, share):
    panel(800, y, 836, h, PALE[color], color)
    text(820, y + 32, name, 22, 700, color)
    text(1616, y + 32, share, 20, 400, INK, "end")


out.append(f'<rect width="1920" height="1080" fill="#fff"/><rect width="1920" height="78" fill="{NAVY}"/>')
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
card(304, 616, 232, 246, RED, "Access", ["May this person ask", "this? Fixed rules", "check the role and", "who owns the claim.", "No AI"], "5")
card(304, 914, 232, 134, RED, "Decline", ["Others' claims, legal", "advice, approvals"], step=28)
card(580, 616, 180, 246, AMBER, "Router", ["What kind of", "question is it?", "Fixed rules.", "No AI"], "6")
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

heads = "".join(f'<marker id="{i}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="{c}"/></marker>' for i, c in (("a", LINE), ("b", BLUE)))
svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080" width="1920" height="1080" font-family="Inter, \'Segoe UI\', Arial, sans-serif">'
       f'<title>LaneSure claims assistant: the whole architecture</title><defs>{heads}'
       '<filter id="s" x="-5%" y="-5%" width="110%" height="115%"><feDropShadow dx="0" dy="2" stdDeviation="3" flood-color="#172033" flood-opacity=".14"/></filter></defs>\n'
       + "\n".join(out) + "\n</svg>\n")
with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    f.write(svg)
