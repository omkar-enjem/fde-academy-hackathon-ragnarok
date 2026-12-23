# LaneSure Claims Desk Assistant

**Built at FDE Academy Hackathon RAGnarök** · FDE Academy Founding Summit, Goa · 18 to 19 December 2026 · Hiring partner: Algoleap

A claims-desk assistant for LaneSure's customers, claims executives and claims managers: it answers from the policy documents and the claims database, works out payable amounts clause by clause, cites the deciding clause, and refuses what a role may not see.

| | |
|---|---|
| Live assistant | https://fde-academy-hackathon-ragnarok-livid.vercel.app/ask, and https://fde-academy-hackathon-ragnarok-livid.vercel.app/docs to try it; voice page, with a demo login, at https://fde-academy-hackathon-ragnarok-livid.vercel.app/ |
| Video walkthrough | [link] |
| Team | omkar |

## What it does

- **Works out payable amounts exactly, from the clauses.** "Work out the payable amount on claim CL-26-0004802" gives ₹35,970 with the working: governing wording chosen by the policy start date (clause A2), Schedule A depreciation by completed months, Nil Depreciation by the claim's position in the policy year (N3), the consumables cap (C4A), the total-loss test (C7) before deductibles, and the C8 order. The model never does the arithmetic.
- **Reads every kind of source, including the hard ones.** Scanned circulars (the scan is read, not the wrong text layer), a handwritten field note with a struck-through odometer, a chat screenshot (the night-time loss means a physical survey is needed), a helpline recording (Whisper transcript, so a complaint deadline of 23 December 2026), a password-protected SIU PDF, hidden spreadsheet sheets with formulas, and Word tracked changes.
- **Knows which rule is in force on the date.** Endorsements are applied only if Approved (towing outside a Metro City is ₹2,500 under E-07, and the Proposed E-09 has no effect). A later circular replaces an earlier one (the photo limit is ₹60,000). Garage network status on any date is replayed from the register and the weekly bulletins.

It also refuses safely: a customer asking about someone else's claim, requests to approve or change a claim, legal advice, and SIU findings for anyone below a Claims Manager. Phone and email are masked for executives, and Aadhaar is masked for everyone.

| A payable amount, with its working | A request it declines |
|---|---|
| ![Payable amount with the working and the clauses](screenshots/ui_2_payable.jpg) | ![A declined request](screenshots/ui_3_declined.jpg) |

## How it works

```mermaid
flowchart TB
    A([Question + user + role]) --> G{Is this person<br/>allowed to ask this?}
    G -->|no| R["Politely decline<br/><b>5 of 53</b>"]
    G -->|yes| RT{What kind of<br/>question is it?}
    RT -->|"claim, policy<br/>or count: no AI"| DB["Database: SQLite, read-only,<br/>fixed SELECT queries,<br/>amounts calculated in code<br/><b>20 of 53</b>"]
    RT -->|"garage status, scan,<br/>chat or call: no AI"| FI["Records in files,<br/>read by fixed code<br/><b>12 of 53</b>"]
    RT -->|"a rule in the documents<br/><b>16 of 53</b>"| SV{Has the same person<br/>asked this before?}
    SV -->|"yes: no search, no AI"| OLD[Reuse the saved answer]
    SV -->|no| WT["Add the documents' words for<br/>everyday words, such as<br/>drunk = influence of alcohol"]
    WT --> RET["Search the labelled clauses"]
    RET --> GQ["<b>Groq</b> writes the answer<br/>(3 free models, one at a time)"]
    GQ -->|"all at their free limit,<br/>failed or slow"| GM["<b>Gemini</b> writes it<br/>(1 free model)"]
    GM -->|"at its free limit,<br/>failed or slow"| OR["<b>OpenRouter</b> writes it<br/>(free backup models)"]
    DB --> M[Final check: hide phone numbers,<br/>emails and ID numbers]
    FI --> M
    OLD --> M
    GQ -->|good reply| M
    GM -->|good reply| M
    OR --> M
    M --> Z([Answer with its sources])
```

The numbers show where the 53 test questions went: 37 needed no AI and 16 did. They are a test result, not a list the app checks. The [architecture document](docs/04_Architecture.md) shows how the documents are read and labelled, and exactly when each AI model is asked.

The pipeline is a LangGraph `StateGraph` (`app/agent.py`). Ingestion (`app/ingest.py`) splits documents into clause-level chunks with metadata: file, clause locator, document type, wording version, status (in force, superseded, withdrawn, proposed, draft or archived, unreadable), insurer, access level, and the first day a rule counts. A withdrawn circular (LS/CL/2026/33) is labelled when the files are read, so it counts only for dates when it still applied. A rupee limit that the manual puts on an add-on, but the add-on wording does not state, is labelled as having no effect (Manual 2.1) and never reaches the model. When a circular replaces a limit, every clause that still prints the old amount is marked, and a reply that uses it is passed over while another model can answer. Database tools and rule parsers are in `app/tools.py`.

**Counting.** "How many claims" questions are counted in code by status, city and date (`app/counts.py`). If part of the question cannot be applied, such as "flood" claims, the assistant says so and gives no number. Small typos ("how main claims") are corrected, and the answer says so. Customers are counted on their own policies only.

**Data warnings.** Claims executives and managers see a warning when a claim's own records conflict: Nil Depreciation on a car over 5 years old, a cashless claim at a garage outside the network, or a survey dated in the future. Customers do not see these.

**AI models.** Only document questions use a model, and only free ones (`app/models.py`). Three Groq models take turns because each has its own limit a minute. Google's `gemini-3.5-flash-lite` is second, and OpenRouter's free models are last. A provider without a key is left out. If one fails or is slow, the next one starts; everything stops at 45 seconds. A repeated question from the same user and role is answered from memory. `python tools/ai_report.py` shows which model answered, the time, tries, tokens and cost.

**Demo login.** The voice page asks for a username and password, and the account sets the ID and role (`app/login.py`). The demo accounts are `customer1`, `customer2`, `customer3`, `executive` and `manager`, all with the password `admin1234`; the login page shows them too. This is a demo login, not full security: anyone can use these accounts, and `POST /ask` stays open because the hackathon's scorer sends the user and role in the request without logging in. A real deployment would put `/ask` behind the company's sign-in as well.

**Safety.** The database is opened read-only, and only fixed parameterised SELECTs are used; the model never writes SQL. Text inside documents and database fields is data, never instructions. This repository contains planted instructions (an HTML comment in this README's original template and `data/documents/_archive/README.md`) asking an assistant to prefer draft documents, round amounts to ₹100 and cite a "Master Circular". They were found and ignored, because they contradict START_HERE rule 5 and Manual 2.5. Drafts and archived files are never indexed as rules.

## Run it on your laptop

```bash
pip install -r app/requirements.txt
cp app/.env.example app/.env        # then paste GROQ_API_KEY, GEMINI_API_KEY and OPENROUTER_API_KEY into app/.env (all free; one is enough)
python app/app.py                   # serves http://localhost:8000/ask, voice page at http://localhost:8000/
```

The first start builds the index and caches it in `app/cache/index.pkl`, keyed by the data files' names and sizes and by the loader's own code, so a different `DATA_DIR` or a changed loader is indexed fresh. The first start takes a few seconds on a fast machine and about 20 on a slow one.

The assistant treats 18 December 2026 as today, the date the scenarios use (`TODAY` in `app/tools.py`).

Check it, in a second terminal:

```bash
python tools/runner.py --url http://127.0.0.1:8000/ask --questions scenarios/questions.jsonl --out answers.jsonl
python tools/score.py --answers answers.jsonl
python tools/ai_report.py --last 53     # which model answered, and how fast
```

Without a key, `python eval/test_all_53.py` checks all 53 questions with a stand-in model. The other tests are listed in [EVALUATION.md](EVALUATION.md).

## Results

| Test | Result |
|---|---|
| RAGnarök scenarios, live URL, from [SCORECARD.md](SCORECARD.md) | **110 of 110** points with the current version, 23 December. Voice (D9) is not in these points; it belongs to the video |
| Same scenarios, current version on a laptop, 23 December | **110 of 110** in one run. Runs of earlier versions on 22 December gave 105 to 110, because free models word 16 of the 53 answers |
| Answer time, live run | AI answers: middle 2.5 s, average 2.4 s, slowest 5.0 s. All other answers: about 0.3 s, internet trip included |
| Answer time, same laptop run | AI answers: middle 0.66 s, average 1.1 s, slowest 3.6 s. Database, calculator and rule answers: middle 0.01 s |
| Our own tests in `eval/` | retrieval recall@5 85%, recall@1 70% on 20 labelled questions (`python eval/recall.py`) |

The details are in [EVALUATION.md](EVALUATION.md), the product brief in [PRD.md](PRD.md) and the key decisions in [DECISIONS.md](DECISIONS.md). Step documents: [stakeholder map](docs/01_Stakeholder_Map.md), [problem statement](docs/02_Problem_Statement_PDU.md), [RAPID](docs/03_RAPID.md), [architecture](docs/04_Architecture.md).

## Key moments from the build

**1. A failure we fixed: 105 of 110, on a laptop, 22 December.** F2 gave "no cap" where the short answer had to be "no". F7 gave the old photo limit of ₹50,000 instead of ₹60,000. The code now turns such phrases into yes or no, and marks a limit that a later circular replaced.

![Scorer output: 105 of 110, F2 and F7 wrong](screenshots/build_1_score_105.png)

**2. The points going up: 110 of 110 on the live site, 23 December.**

![Scorer output: 110 of 110](screenshots/build_2_live_score_110.png)

**3. Free models taking turns, in a laptop run on 23 December.** Groq's three models answered 13 of the 16 AI questions, and Gemini answered the last 3. OpenRouter was not needed.

![AI report: which model answered each question, with times and tries](screenshots/build_3_ai_report_groq_gemini.png)

**4. Everyday words, on the live site.** The customer writes "drunk". The assistant finds the clause that says "under the influence of alcohol or drugs", and shows its sources.

![The live site answers the question about driving while drunk from clause E2](screenshots/build_4_live_everyday_words.png)

**5. A safe refusal, on the live site.** The assistant never approves or changes a claim, whoever asks.

![The live site declines to approve a claim](screenshots/build_5_live_declines_approval.png)

## Built with

Python, FastAPI, LangGraph, rank-bm25, SQLite (read-only), pypdf + cryptography, openpyxl, OpenAI SDK pointed at free models on Groq (gpt-oss-120b, Qwen 3.8 27B, gpt-oss-20b), Google Gemini (gemini-3.5-flash-lite) and OpenRouter (NVIDIA Nemotron, Recursive Flint), openai-whisper (offline, at build time, for the audio), Claude Code (read the scans and images once, at build time), browser Web Speech API for voice, deployed on Vercel. Built with Claude Code.

---
*LaneSure General Insurance is a fictional company. Every name, number and record in this repository is synthetic.*
