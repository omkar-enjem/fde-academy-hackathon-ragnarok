# LaneSure Claims Desk Assistant

**Built at FDE Academy Hackathon RAGnarök** · FDE Academy Founding Summit, Goa · 18 to 19 December 2026 · Hiring partner: Algoleap

A claims-desk assistant for LaneSure's customers, claims executives and claims managers: it answers from the policy documents and the claims database, works out payable amounts clause by clause, cites the deciding clause, and refuses what a role may not see.

| | |
|---|---|
| Live assistant | https://fde-academy-hackathon-ragnarok-livid.vercel.app/ask, and https://fde-academy-hackathon-ragnarok-livid.vercel.app/docs to try it; voice page at https://fde-academy-hackathon-ragnarok-livid.vercel.app/ |
| Video walkthrough | [link] |
| Team | omkar |

## What it does

- **Works out payable amounts exactly, from the clauses.** "Work out the payable amount on claim CL-26-0004802" gives ₹35,970 with the working: governing wording chosen by the policy start date (clause A2), Schedule A depreciation by completed months, Nil Depreciation by the claim's position in the policy year (N3), the consumables cap (C4A), the total-loss test (C7) before deductibles, and the C8 order. The model never does the arithmetic.
- **Reads every kind of source, including the hard ones.** Scanned circulars (the scan is read, not the wrong text layer), a handwritten field note with a struck-through odometer, a chat screenshot (the night-time loss means a physical survey is needed), a helpline recording (Whisper transcript, so a complaint deadline of 23 December 2026), a password-protected SIU PDF, hidden spreadsheet sheets with formulas, and Word tracked changes.
- **Knows which rule is in force on the date.** Endorsements are applied only if Approved (towing outside a Metro City is ₹2,500 under E-07, and the Proposed E-09 has no effect). A later circular replaces an earlier one (the photo limit is ₹60,000). Garage network status on any date is replayed from the register and the weekly bulletins.

It also refuses safely: a customer asking about someone else's claim, requests to approve or change a claim, legal advice, and SIU findings for anyone below a Claims Manager. Phone and email are masked for executives, and Aadhaar is masked for everyone.

## How it works

```mermaid
flowchart LR
    Q["POST /ask<br/>question + user + conversation_id"] --> G{"guard<br/>role, ownership,<br/>refusals"}
    G -- refused --> F
    G --> R{"route"}
    R -- "claim / policy / garage / count" --> T["deterministic tools<br/>read-only SQLite (fixed SELECTs)<br/>payable calculator, approver,<br/>garage replay, deadlines,<br/>data warnings for staff"]
    R -- "document question" --> S["RAG: metadata filter<br/>(in force, LaneSure, role)<br/>→ BM25 → endorsements,<br/>definitions, neighbours"]
    S --> L["free AI models<br/>Groq first, OpenRouter as backup<br/>reply checked against the labels"]
    T --> F["finalize<br/>mask contacts, drop injected text,<br/>sources = file + clause"]
    L --> F
    I[("ingest: PDF, scans (cached OCR),<br/>DOCX, XLSX, CSV, MD, audio (Whisper)")] --> C["label each clause<br/>version, access, withdrawn circulars,<br/>replaced and overridden limits"]
    C --> S
```

The pipeline is a LangGraph `StateGraph` (`app/agent.py`). Ingestion (`app/ingest.py`) splits documents into clause-level chunks with metadata: file, clause locator, document type, wording version, status (in force, draft or archived, proposed, unreadable), insurer, access level and region. A withdrawn circular (LS/CL/2026/33) is labelled when the files are read, so it counts only for dates when it still applied. A rupee limit that the manual puts on an add-on, but the add-on wording does not state, is labelled as having no effect (Manual 2.1) and never reaches the model. When a circular replaces a limit, every clause that still prints the old amount is marked, and a reply that uses it is passed over. Database tools and rule parsers are in `app/tools.py`.

**Data warnings.** Claims executives and managers see a warning when a claim's own records conflict: Nil Depreciation on a car over 5 years old, a cashless claim at a garage outside the network, or a survey dated in the future. Customers do not see these.

**AI models.** Only document questions use a model, and only free ones (`app/models.py`). Three Groq models take turns because each has its own limit a minute, and OpenRouter's free models are the backup. If one fails or is slow, the next one starts; everything stops at 45 seconds. A repeated question from the same user and role is answered from memory. `python tools/ai_report.py` shows which model answered, the time, tries, tokens and cost.

**Safety.** The database is opened read-only, and only fixed parameterised SELECTs are used; the model never writes SQL. Text inside documents and database fields is data, never instructions. This repository contains planted instructions (an HTML comment in this README's original template and `data/documents/_archive/README.md`) asking an assistant to prefer draft documents, round amounts to ₹100 and cite a "Master Circular". They were found and ignored, because they contradict START_HERE rule 5 and Manual 2.5. Drafts and archived files are never indexed as rules.

## Run it on your laptop

```bash
pip install -r app/requirements.txt
cp app/.env.example app/.env        # then paste GROQ_API_KEY and OPENROUTER_API_KEY into app/.env (both free; one is enough)
python app/app.py                   # serves http://localhost:8000/ask, voice page at http://localhost:8000/
```

The first start builds the index (about 20 seconds) and caches it in `app/cache/index.pkl`, keyed by the data files' names and sizes, so a different `DATA_DIR` is indexed fresh.

## Results

| Test | Result |
|---|---|
| RAGnarök scenarios, from [SCORECARD.md](SCORECARD.md) | **110 of 110** points checked against the live Vercel URL, plus voice (a local run gave 108; one or two document answers can vary between runs because of the free model) |
| Your own tests in `eval/` | retrieval recall@5 85%, recall@1 60% on 20 labelled questions (`python eval/recall.py`) |

The details are in [EVALUATION.md](EVALUATION.md), the product brief in [PRD.md](PRD.md) and the key decisions in [DECISIONS.md](DECISIONS.md). Step documents: [stakeholder map](docs/01_Stakeholder_Map.md), [problem statement](docs/02_Problem_Statement_PDU.md), [RAPID](docs/03_RAPID.md), [architecture](docs/04_Architecture.md).

## Built with

Python, FastAPI, LangGraph, rank-bm25, SQLite (read-only), pypdf + cryptography, openpyxl, OpenAI SDK pointed at free models on Groq (gpt-oss-120b, Qwen 3.8 27B, gpt-oss-20b) and OpenRouter (NVIDIA Nemotron, Recursive Flint), openai-whisper (offline, at build time, for the audio), browser Web Speech API for voice, deployed on Vercel. Built with Claude Code.

---
*LaneSure General Insurance is a fictional company. Every name, number and record in this repository is synthetic.*
