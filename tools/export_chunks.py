"""Writes the chunks in app/cache/index.pkl to two Excel files that a person can read, in docs/chunks/.

all_chunks.xlsx     every chunk with its labels, one row each, and a list of the files
sample_chunks.xlsx  a few examples; the first column is the row's number in the full list

This repository is public, so the text of chunks that only managers may see is left out, and Aadhaar numbers are masked.
The rows and their labels are all there.

Usage: python tools/export_chunks.py     run it again after the index changes
"""
import os
import pickle
import re

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "chunks")
HIDDEN = "[Text left out: only a claims manager may see this chunk, and this repository is public]"
AADHAAR = re.compile(r"\b\d{4}[ -]?\d{4}[ -]?(\d{4})\b")
NOT_SEARCHED = ("notice", "it_export", "regional_memo")     # the same document types as in app/agent.py, `eligible`

# (file, place in file) of the examples, and the plain name of each kind of document
SAMPLES = [("02_Policy_Wording_Private_Car_v3.pdf", "clause F1", "Policy"),
           ("01_Policy_Wording_Private_Car_v4.pdf", "clause F1", "Policy"),
           ("15_Policy_Wording_Private_Car_v5.pdf", "clause F1", "Policy"),
           ("02_Policy_Wording_Private_Car_v3.pdf", "Schedule A", "Policy"),
           ("15_Policy_Wording_Private_Car_v5.pdf", "clause C4A", "Policy"),
           ("03_Addon_Covers_Wording.pdf", "clause N2", "Add-on"),
           ("04_Claims_Desk_SOP.docx", "section 5", "Claims desk procedure"),
           ("08_Customer_FAQ.md", "para 3", "FAQ"),
           ("16_Motor_Claims_Manual_2026.pdf", "section 9.5", "Manual"),
           ("Circular_LS-CL-2026-44_scanned.pdf", "page 1", "Circular"),
           ("07_Network_Garages_as_of_2026-11-01.xlsx", "sheet Network", "Garage list"),
           ("SV-26-0002811_field_note.jpg", "image", "Handwritten field note"),
           ("helpline_recording_0412.wav", "transcript", "Call recording"),
           ("23_SIU_Case_Summaries_Nov2026.pdf", "CL-26-0004832", "Special investigation"),
           ("Sahyadri_General_DriveSecure_Brochure.pdf", None, "Brochure"),
           ("08_Customer_FAQ_2025.md", "para 3", "FAQ"),
           ("Policy_Wording_Private_Car_v6_DRAFT.pdf", "clause C4", "Policy")]
FORMATS = {"text_pdf": "PDF", "word": "Word", "markdown": "Text file", "scan": "Scan", "spreadsheet": "Excel",
           "image": "Image", "audio": "Audio", "protected_pdf": "Password-protected PDF"}


def text_of(c):
    return HIDDEN if c["access"] != "all" else AADHAAR.sub(r"XXXX XXXX \1", c["text"])


def searched(c):
    """Whether document search may use this chunk, by the rules in app/agent.py (`in_effect` and `eligible`)."""
    if c["insurer"] != "LaneSure" or c.get("no_effect") or c["doc_type"] in NOT_SEARCHED:
        return "No"
    if c["status"] == "withdrawn":
        return f"Only for dates before {c['effective_to']}"
    if c["status"] != "in_force":
        return "No"
    if c["access"] != "all":
        return "Managers only"
    return f"From {c['applies_from']}" if (c.get("applies_from") or "") > "2026-12-18" else "Yes"     # the data's "today"


def sheet(ws, head, rows, widths, freeze):
    ws.append(head)
    for r in rows:
        ws.append(r)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3A5F")
    for row in ws.iter_rows():
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if isinstance(cell.value, str):
                cell.data_type = "s"          # a text that starts with "=" is not a formula
    for col, w in zip(ws.iter_cols(min_row=1, max_row=1), widths):
        ws.column_dimensions[col[0].column_letter].width = w
    ws.freeze_panes = freeze
    ws.auto_filter.ref = ws.dimensions


def main():
    with open(os.path.join(ROOT, "app", "cache", "index.pkl"), "rb") as f:
        chunks = pickle.load(f)["chunks"]
    os.makedirs(OUT, exist_ok=True)

    wb = openpyxl.Workbook()
    files = {}
    for c in chunks:
        files.setdefault((c["file"], c["doc_type"]), []).append(searched(c))
    sheet(wb.active, ["File", "Type", "Chunks", "In document search?"],
          [[f, t, len(s), s[0] if len(set(s)) == 1 else "Partly"] for (f, t), s in files.items()], [52, 20, 10, 28], "A2")
    wb.active.title = "Files"
    sheet(wb.create_sheet("All chunks"),
          ["No.", "File", "Place in file", "Text", "Words", "Type", "Version", "Status", "Starts on", "Insurer", "Who may see",
           "Region", "Read from", "In document search?"],
          [[i, c["file"], c["locator"], text_of(c), len(c["text"].split()), c["doc_type"], c["version"], c["status"],
            c["effective_from"], c["insurer"], c["access"], c["region"], c["source_kind"], searched(c)]
           for i, c in enumerate(chunks, 1)],
          [7, 40, 30, 90, 8, 18, 9, 18, 12, 12, 13, 10, 15, 28], "D2")
    wb.save(os.path.join(OUT, "all_chunks.xlsx"))

    rows = []
    for file, place, kind in SAMPLES:
        i, c = next((i, c) for i, c in enumerate(chunks, 1) if c["file"] == file and place in (None, c["locator"]))
        rows.append([i, text_of(c), file, c["locator"], kind, FORMATS[c["source_kind"]], c["version"] or "-",
                     c["status"].replace("_", " ").capitalize(), c["effective_from"] or "-",
                     "Other company" if c["insurer"] == "other" else c["insurer"],
                     "Everyone" if c["access"] == "all" else "Managers only", searched(c)])
    wb = openpyxl.Workbook()
    wb.active.title = "Sample chunks"
    sheet(wb.active, ["No. in full list", "What the chunk says", "File", "Clause or place in file", "Type (kind of document)",
                      "Read from (file format)", "Version", "Status", "Starts on", "Insurer", "Who may see it",
                      "Used in document search?"], rows, [10, 70, 40, 20, 22, 20, 10, 18, 13, 16, 16, 18], "C2")
    wb.save(os.path.join(OUT, "sample_chunks.xlsx"))
    print(f"{len(chunks)} chunks from {len({c['file'] for c in chunks})} files, {len(rows)} samples, written to {OUT}")


if __name__ == "__main__":
    main()
