# Evaluation

## Scorecard

**110 of 110 points** from the official runner and scorer against the live Vercel deployment (an earlier run against the local server gave 108 of 110). Local run details: points from the official runner and scorer against the local server (`python app/app.py`, then `tools/runner.py` and `tools/score.py`): Level 1 7 of 7, Level 2 26 of 28, Level 3 51 of 51, Level 4 24 of 24. Voice (D9) is shown in the video. The one miss in that run was F2 (Engine Protect cap). See [SCORECARD.md](SCORECARD.md).

Runs vary slightly from one run to the next because the free models are not deterministic. The questions that answer from code (claims, payable amounts, approvers, garages, counts, refusals, media) are identical on every run; only the document questions that the model words can change. In local runs the ones that sometimes fail are A2/D2 (tyres under Nil Depreciation; the model sometimes misses that clause N2 keeps tyre depreciation) and F2 (the model sometimes takes the manual's ₹50,000 Engine Protect figure although the add-on wording, which prevails, has no cap).

## Retrieval

- **Test set:** `eval/retrieval.jsonl`, 20 questions, each labelled with the file and clause that decide it, and its kind of source.
- **Command:** `python eval/recall.py` (add `--no-xref` for the baseline without expansion).

| kind | n | recall@1 | recall@5 |
|---|---|---|---|
| all | 20 | 60% | 85% |
| text PDF | 12 | 58% | 83% |
| scan | 2 | 50% | 100% |
| image | 1 | 100% | 100% |
| Word | 2 | 50% | 100% |
| spreadsheet | 2 | 100% | 100% |
| audio | 1 | 0% | 0% |

The audio miss is expected: the recording is used by a deterministic handler (complaint deadline) rather than by search, and transcripts are ranked low so that call chatter does not outrank rules.

**Retrieval change measured:** following cross-references (Annexure C endorsements that amend a manual section, the definition of a term used in a chunk, and neighbouring clauses). recall@5 went from 75% to 85% overall, and from 67% to 83% for text PDFs. Scenario F1 (towing outside a Metro City, ₹2,500 from endorsement E-07) only passes with it.

## Your own tests

20 retrieval questions in `eval/retrieval.jsonl`, chosen to cover every kind of source and the traps: rules that changed (circulars, endorsements, the 2027 addendum), wording versions, definitions, and media. Run: `python eval/recall.py`. The full scenario run without a server: `python tools/run_local.py`.

## One improvement you measured

| What you changed | Points before | Points after | Kept? |
|---|---|---|---|
| Cross-reference following + authority labels in the prompt + adding the excerpt that contains the answer's figure to the sources | 47 of 53 questions | 51 of 53 questions | Yes |

## Anything else you measured

- Answer time: database and calculation answers about 10 ms; document answers 7 to 25 seconds (one model call, first version, 19 December).
- Model calls: 37 of 53 scenario questions use no model; about 16 calls for a full run.
- AI step: `python eval/test_ai.py` runs 14 checks with stand-in models, so it needs no key. It covers free models only, busy, broken and slow models, the time limit, saved answers, and "the wording beats the manual" in four phrasings, limits that a circular replaced, and answers that contradict a checked rule.
- Local run on 22 December 2026 with a Groq key (times only): Groq answered 7 of the 16 AI questions in 0.5 to 1.1 s; after its tokens-a-minute limit was reached, the other 9 went to slower OpenRouter models and took 5.7 to 19.1 s. With two more Groq models and a short wait for them, the 16 answers took 0.5 to 10.3 s (average 2.4 s), and the score was 105 of 110. The two misses:
  - F2: the answer was right, but the short answer was "no cap" instead of "no". The code now turns such phrases into yes or no.
  - F7: the model put wording clause F3 (₹50,000) above circular 2026/43 (₹60,000), although both were in front of it. The code now marks the replaced limit when the files are read, and passes over a reply that still uses it.
  - Both fixes pass with stand-in models. With real models, the first run that had them scored 106 of 110: F2 and F7 passed, on the same models that had failed them. The new misses were D2 (Hinglish, wrong short answer) and F5 (right answer, but the deciding section 3.4 was not among the sources).
- A second local run that evening scored 110 of 110, with AI answers in 0.5 to 10.7 s (average 2.2 s). Its token counts and model order match the version before the two fixes, so it shows how much the score can move between runs, not that the fixes work.
- All 53 questions without a key: `python eval/test_all_53.py`. The 37 that need no AI are scored with the official key and all pass. For the 16 AI questions, a stand-in model gives the right content in many careless forms (13 or so ways to write the short answer, and any single excerpt as the only source), and the official scorer must still accept the result. It cannot show whether a real model reads the clause correctly.
- Local run after that cross-check (22 December 2026, 7:39 PM India time): 110 of 110, D2 and F5 included. All 16 AI answers came from free Groq models (6 gpt-oss-120b, 5 qwen3.8-27b, 5 gpt-oss-20b). Middle time 0.88 s, average 2.3 s; 12 of 16 took 1.2 s or less, and the slowest 9.8 s. The slow ones came with Groq's per-minute limit, which turned away 10 tries. This is one run on one computer; the live site is not scored yet.
- The questions land on different models in each run, so one run can miss a weak model. `python eval/model_matrix.py` asks all 16 AI questions on each Groq model, scores them with the official key and prints every miss: 48 requests, about 5 minutes. Results are still to be added.
- Which model answered, time, tries, tokens and cost: recorded for each question in `app/logs/answers.jsonl` (not in GitHub). `python tools/ai_report.py --last 53` prints the tables after a full run.
- Index build: about 20 seconds on first start, then loaded from the cache.
