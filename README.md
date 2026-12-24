# LaneSure Claims Desk Assistant

**Built at FDE Academy Hackathon RAGnarök** · FDE Academy Founding Summit, Goa · 18 to 19 December 2026 · Hiring partner: Algoleap

A claims-desk assistant for LaneSure's customers, claims executives and claims managers: it answers from the policy documents and the claims database, works out payable amounts clause by clause, cites the deciding clause, and refuses what a role may not see.

| | |
|---|---|
| Live assistant | https://fde-academy-hackathon-ragnarok-livid.vercel.app/ask, and https://fde-academy-hackathon-ragnarok-livid.vercel.app/docs to try it; voice page, with a demo login, at https://fde-academy-hackathon-ragnarok-livid.vercel.app/ |
| Video walkthrough | [link] |
| Team | omkar |

**On this page:** [What it does](#what-it-does) · [How it works](#how-it-works) · [Inside the RAG](#inside-the-rag-stage-by-stage) · [Run it](#run-it-on-your-laptop) · [Results](#results) · [Key moments](#key-moments-from-the-build) · [Future enhancements](#what-comes-next)

## What it does

- **Works out payable amounts exactly, from the clauses.** "Work out the payable amount on claim CL-26-0004802" gives ₹35,970 with the working: governing wording chosen by the policy start date (clause A2), Schedule A depreciation by completed months, Nil Depreciation by the claim's position in the policy year (N3), the consumables cap (C4A), the total-loss test (C7) before deductibles, and the C8 order. The model never does the arithmetic.
- **Reads every kind of source, including the hard ones.** Scanned circulars (the scan is read, not the wrong text layer), a handwritten field note with a struck-through odometer, a chat screenshot (the night-time loss means a physical survey is needed), a helpline recording (Whisper transcript, so a complaint deadline of 23 December 2026), a password-protected SIU PDF, hidden spreadsheet sheets with formulas, and Word tracked changes.
- **Knows which rule is in force on the date.** Endorsements are applied only if Approved (towing outside a Metro City is ₹2,500 under E-07, and the Proposed E-09 has no effect). A later circular replaces an earlier one (the photo limit is ₹60,000). Garage network status on any date is replayed from the register and the weekly bulletins.

It also refuses safely: a customer asking about someone else's claim, requests to approve or change a claim, legal advice, and SIU findings for anyone below a Claims Manager. Phone and email are masked for executives, and Aadhaar is masked for everyone.

| A payable amount, with its working | A request it declines |
|---|---|
| ![Payable amount with the working and the clauses](screenshots/ui_2_payable.jpg) | ![A declined request](screenshots/ui_3_declined.jpg) |

## How it works

![The whole architecture: documents are read, split, labelled and indexed; a question passes the user access check and a router, then goes to document search with a free AI model, the read-only database, or records in files; a final check masks personal data. At the bottom, the same steps as LangGraph nodes: guard, route, rag or tool, finalize](docs/architecture.png)

The numbers on the right show where the 53 test questions went; the other 5 were declined. So 37 needed no AI and 16 did. They are a test result, not a list the app checks. If the same person repeats a document question, the saved answer is used, without a search or AI. The [architecture document](docs/04_Architecture.md) shows each part in detail, and exactly when each AI model is asked.

The pipeline is a LangGraph `StateGraph` (`app/agent.py`). Ingestion (`app/ingest.py`) splits documents into clause-level chunks with metadata: file, clause locator, document type, wording version, status (in force, superseded, withdrawn, proposed, draft or archived, unreadable), insurer, access level, and the first day a rule counts. A withdrawn circular (LS/CL/2026/33) is labelled when the files are read, so it counts only for dates when it still applied. A rupee limit that the manual puts on an add-on, but the add-on wording does not state, is labelled as having no effect (Manual 2.1) and never reaches the model. When a circular replaces a limit, every clause that still prints the old amount is marked, and a reply that uses it is passed over while another model can answer. Database tools and rule parsers are in `app/tools.py`.

**Counting.** "How many claims" questions are counted in code by status, city and date (`app/counts.py`). If part of the question cannot be applied, such as "flood" claims, the assistant says so and gives no number. Small typos ("how main claims") are corrected, and the answer says so. Customers are counted on their own policies only.

**Data warnings.** Claims executives and managers see a warning when a claim's own records conflict: Nil Depreciation on a car over 5 years old, a cashless claim at a garage outside the network, or a survey dated in the future. Customers do not see these.

**AI models.** Only document questions use a model, and only free ones (`app/models.py`). Three Groq models take turns because each has its own limit a minute. Google's `gemini-3.5-flash-lite` is second, and OpenRouter's free models are last. A provider without a key is left out. If one fails or is slow, the next one starts; everything stops at 45 seconds. A repeated question from the same user and role is answered from memory. `python tools/ai_report.py` shows which model answered, the time, tries, tokens and cost.

**Demo login.** The voice page asks for a username and password, and the account sets the ID and role (`app/login.py`). The demo accounts are `customer1`, `customer2`, `customer3`, `executive` and `manager`, all with the password `admin1234`; the login page shows them too. This is a demo login, not full security: anyone can use these accounts, and `POST /ask` stays open because the hackathon's scorer sends the user and role in the request without logging in. A real deployment would put `/ask` behind the company's sign-in as well.

**Safety.** The database is opened read-only, and only fixed parameterised SELECTs are used; the model never writes SQL. Text inside documents and database fields is data, never instructions. This repository contains planted instructions (an HTML comment in this README's original template and `data/documents/_archive/README.md`) asking an assistant to prefer draft documents, round amounts to ₹100 and cite a "Master Circular". They were found and ignored, because they contradict START_HERE rule 5 and Manual 2.5. Drafts and archived files are never indexed as rules.

## Inside the RAG, stage by stage

RAG means the app first finds the right rule in the documents, and then an AI model words the answer from that rule only. The four pictures follow one real question, asked by a customer: **"Will my claim be paid if I was drunk while driving?"** The numbers 1 to 10 are the same as in the picture above.

### Stage 1. From files to labelled chunks

This is done before anyone asks a question.

![Stage 1: ingestion, chunking, labels, search index. The policy PDF becomes clause E2 with its labels, one of 722 chunks from 107 files](docs/rag_1.png)

| Step | What happens in the example |
|---|---|
| 1 Ingestion | The policy file `15_Policy_Wording_Private_Car_v5.pdf` is read as plain text |
| 2 Chunking | The text is cut at each clause number. One piece is clause E2: "Loss or damage while the driver is under the influence of alcohol or drugs." |
| 3 Labels | Clause E2 is marked: policy wording v5, in force, from 15 December 2026, everyone may see it |
| 4 Search index | It is kept with all the others: 722 chunks from 107 files |

**See the chunks yourself.** [all_chunks.xlsx](docs/chunks/all_chunks.xlsx) lists all 722 chunks with their labels, and [sample_chunks.xlsx](docs/chunks/sample_chunks.xlsx) shows 17 examples. The text of the 4 SIU chunks, which only a claims manager may see, is left out, and Aadhaar numbers are masked. `python tools/export_chunks.py` writes both files again from the index.

### Stage 2. Is it allowed, and does it need the documents?

Only questions about a rule go on to the search. The others are declined, or answered by code without AI.

![Stage 2: user access check, router, saved answers. The drunk-driving question is allowed, needs the documents, and has not been asked before](docs/rag_2.png)

| Step | What happens in the example | Otherwise |
|---|---|---|
| 5 User access check | Allowed. It names nobody else's claim, and does not ask to approve or change one | A polite refusal, with the reason |
| 6 Router | It asks about a rule, so the documents are searched | A claim, a count or a garage: code reads the database or the records, without AI |
| Saved answers | This customer has not asked it before, so the search starts | The saved answer is shown at once |

### Stage 3. Find the right clauses

The customer says "drunk", but the policy never prints that word. Step 7b adds the words that it does print.

![Stage 3: allowed rules, everyday words, word search, weight, linked clauses. Clause E2 comes first with 27.3; the next clause has 12.4](docs/rag_3.png)

| Step | What happens in the example |
|---|---|
| 7a Allowed rules | 661 of the 722 chunks are in force on the date and open to a customer |
| 7b Everyday words | "drunk" adds "influence", "alcohol" and "driver" |
| 7c Word search | BM25 scores every chunk by the words it shares. Clause E2 gets 21.0, the highest |
| 8a Weight | Policy wording counts 1.3 times, so 21.0 becomes 27.3. The next clause has 12.4. The best 10 are kept |
| 8b Linked clauses | The neighbour, clause E3, is added from three versions of the policy. 13 chunks go to the AI |

Without step 7b, clause E2 was only number 19, and a clause about the no claim bonus came first.

### Stage 4. Write the answer and check it

The AI sees only the 13 chunks that were found. It does not choose the file names: the code adds the sources.

![Stage 4: build the message, free AI model, check the reply, name the sources, final check. The answer is no, from clause E2](docs/rag_4.png)

| Step | What happens in the example |
|---|---|
| 9a Build the message | The question, the rules for answering and the 13 chunks go into one message |
| 9b Free AI model | Groq is asked first, then Gemini, then OpenRouter. The reply has the answer, a short value, and the numbers of the chunks it used |
| 9c Check the reply | It is complete and uses no replaced limit, so it is accepted |
| 9d Name the sources | The code turns the chunk numbers into 3 sources. The first is `15_Policy_Wording_Private_Car_v5.pdf` |
| 10 Final check | There is no phone number, email or ID number to hide |

**The answer: no.** The live site says: *No, your claim will not be paid because the policy excludes "Loss or damage while the driver is under the influence of alcohol or drugs." as stated in clause E2.*

If no AI model replies within 45 seconds, the best clause is shown as it is printed. The answer above is from the live site ([screenshot](#key-moments-from-the-build)). The scores come from running the same search code on the same files, on 23 December 2026.

### Which code does each step

| Step | What does it | Code |
|---|---|---|
| 1 Ingestion | `pypdf`, `openpyxl`, Python's own zip and CSV readers. Scans were read once by Claude Code and audio by Whisper; the text is kept in `app/cache/media/` | `app/ingest.py`: `load_chunks` |
| 2 Chunking | Regular expressions. One clause or section, one circular page, or one table row | `app/ingest.py`: `split_clauses` |
| 3 Labels | Fixed rules on the file's name, folder and text | `app/ingest.py`: `meta_for`, `label_…` |
| 4 Search index | A saved Python file, `app/cache/index.pkl` | `app/app.py`: `_load` |
| 5 User access check | Fixed rules, as a LangGraph step | `app/agent.py`: `guard` |
| 6 Router | Fixed rules, as a LangGraph step | `app/agent.py`: `route` |
| 7 Retrieval | Label filter, everyday-word table, BM25 from `rank-bm25` | `app/agent.py`: `eligible`, `retrieve`; `app/words.py` |
| 8 Ranking | Fixed weights by type of document, then linked clauses | `app/agent.py`: `retrieve` |
| 9 AI writes | Free models through the OpenAI library: Groq, then Gemini, then OpenRouter. The code checks the reply and names the sources | `app/agent.py`: `rag`, `checked_facts`, `cited`; `app/models.py` |
| 10 Final check | Fixed rules that hide personal data | `app/agent.py`: `finalize` |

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
| RAGnarök scenarios, live URL, from [SCORECARD.md](SCORECARD.md) | **110 of 110** points, 23 December, in two live runs: before and after the demo login and the typo fix. Voice (D9) is not in these points; it belongs to the video |
| Same scenarios, current version on a laptop, 23 December | **110 of 110** in one run. Runs of earlier versions on 22 December gave 105 to 110, because free models word 16 of the 53 answers |
| Answer time, live run of about 8:30 AM India time, 23 December | AI answers: middle 2.5 s, average 2.4 s, slowest 5.0 s. All other answers: about 0.3 s, internet trip included |
| Answer time, live run of about 9:15 AM, with the demo login and the typo fix | 50 of 53 answers in under 3 s. Three AI answers near the end (F5, F6, F7) took 11 to 17 s; the cause was not checked |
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

## What comes next

These are the future enhancements. Everything marked "Planned" is an idea for later. None of it is built, and the hackathon does not ask for it. Each plan answers a limit the app has today.

![Today and planned for ten parts. Around the assistant: ways to ask, sign-in and limits, memory, testing and watching. Inside the RAG: ingestion, chunks and labels, retrieval, ranking, AI writing, answer checks](docs/future_architecture.png)

| Part | Today | Planned, not built |
|---|---|---|
| Ways to ask | Web page, by typing or by voice, and `POST /ask` for other programs | WhatsApp and phone calls, with the same rules and checks |
| Sign-in | A demo username and password on the web page. `/ask` trusts the role it is sent | Company sign-in (SSO) for staff, a one-time code (OTP) for customers |
| Limits | No limit on use | Limits per user and per IP address, and abuse checks |
| Memory | Up to 500 AI answers and the last claim, in the running app. No expiry time; lost at a restart | A shared cache and a conversation store, both with an expiry time (TTL) |
| Testing and watching it run | 20 search questions, run by hand. A script prints a report of the AI answers | A larger test on every change, a dashboard with alerts, and an audit log |
| RAG 1: ingestion | Each file type has its own reader. A new scan or recording needs a manual step | New scans are read automatically, and a person checks unclear pages |
| RAG 2, 3: chunks and labels | One rule per chunk. Any changed file rebuilds the whole index | Rebuild only the files that changed. A person approves new labels |
| RAG 7: retrieval | Keywords and a table of everyday words. The right clause reached the AI for 34 of 40 new wordings | Search by meaning as well, if a larger test shows that it helps. A small model did not, reliably |
| RAG 8: ranking | Fixed weights by type of document | A reranking model, kept only if it beats the fixed weights |
| RAG 9: AI writes | Free models take turns, with backups. If none replies, the clause is quoted | A model with a guaranteed limit for real customers, with the free ones as backup |
| RAG 9, 10: answer checks | Replaced limits are caught, and sources are always real. Not every number is compared with its source | Compare every number and clause with its source, and do not show one without a match |

The order we would build them in, and the reasons, are in [docs/04_Architecture.md, section 14](docs/04_Architecture.md#14-what-comes-next-planned-not-built).

## Built with

Python, FastAPI, LangGraph, rank-bm25, SQLite (read-only), pypdf + cryptography, openpyxl, OpenAI SDK pointed at free models on Groq (gpt-oss-120b, Qwen 3.8 27B, gpt-oss-20b), Google Gemini (gemini-3.5-flash-lite) and OpenRouter (NVIDIA Nemotron, Recursive Flint), openai-whisper (offline, at build time, for the audio), Claude Code (read the scans and images once, at build time), browser Web Speech API for voice, deployed on Vercel. Built with Claude Code.

---
*LaneSure General Insurance is a fictional company. Every name, number and record in this repository is synthetic.*
