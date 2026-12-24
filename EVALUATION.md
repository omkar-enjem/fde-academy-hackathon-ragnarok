# Evaluation

## Scorecard

All runs use the official runner and scorer (`tools/runner.py`, `tools/score.py`). Voice (D9) is not in these points; it belongs to the video.

| Date | Where | Version | Points | Misses |
|---|---|---|---|---|
| before 22 December's changes | laptop | first version | 108 of 110 | F2 |
| before 22 December's changes | live Vercel URL | first version | 110 of 110 | none |
| 22 December | laptop | three Groq models | 105 of 110 | F2, F7 |
| 22 December | laptop | the same version again | 110 of 110 | none |
| 22 December | laptop | replaced limits and reply check added | 106 of 110 | D2, F5 |
| 22 December, 7:39 PM India time | laptop | after the cross-check of all 53 | 110 of 110 | none |
| 23 December, 7:36 AM India time | laptop | Gemini added after Groq, before the word table | 110 of 110 | none |
| 23 December, about 8:20 AM India time | laptop | table of everyday words added | 110 of 110 | none |
| 23 December, about 8:30 AM India time | live Vercel URL, [SCORECARD.md](SCORECARD.md) | the same version | 110 of 110 | none |
| 23 December, about 9:15 AM India time | live Vercel URL | demo login and typo fix for count questions added | 110 of 110 | none |
| 24 December, about 1:30 PM India time | live Vercel URL | current version, wording chosen by the policy's start date, claim and policy facts added | **110 of 110** | none |

The current version has been on the live site since 24 December 2026, and SCORECARD.md is from the live run of about 8:30 AM.

Scores move between runs because free models word 16 of the 53 answers. The other 37 (claims, payable amounts, approvers, garages, counts, refusals, media) come from code and are the same in every run. The fixes after each miss are described under "Anything else you measured". One full score is good evidence, not proof that every later run will match it.

## Retrieval

- **Test set:** `eval/retrieval.jsonl`, 20 questions, each labelled with the file and clause that decide it, and its kind of source.
- **Command:** `python eval/recall.py` (add `--no-xref` for the baseline without expansion).

| kind | n | recall@1 | recall@5 |
|---|---|---|---|
| all | 20 | 70% | 85% |
| text PDF | 12 | 67% | 83% |
| scan | 2 | 50% | 100% |
| image | 1 | 100% | 100% |
| Word | 2 | 100% | 100% |
| spreadsheet | 2 | 100% | 100% |
| audio | 1 | 0% | 0% |

The audio miss is expected: the recording is used by a deterministic handler (complaint deadline) rather than by search, and transcripts are ranked low so that call chatter does not outrank rules.

**Retrieval change measured:** following cross-references (Annexure C endorsements that amend a manual section, the definition of a term used in a chunk, and neighbouring clauses). recall@5 went from 75% to 85% overall, and from 67% to 83% for text PDFs. Scenario F1 (towing outside a Metro City, ₹2,500 from endorsement E-07) only passes with it.

**Wording version chosen before the search (24 December).** Until then, a policy start date other than "today" left versions 3, 4 and 5 all in the search, and the AI model could quote the wrong one: a policy from 1 June 2025 got 48 hours instead of 7 days. Now the start date in the question, the policy record or the customer's own policy decides the wording, and only that wording is searched. On the 20 questions above, recall@5 rose from 85% to 90%.

**Second retrieval change measured: everyday words (23 December).** The search finds only words that the documents print. `app/words.py` adds the printed word next to the everyday one, such as "influence alcohol" next to "drunk", in English and Hinglish, and drops filler words. The status, date and role filters still run first. On the 20 questions above, recall@1 rose from 60% to 70% and recall@5 stayed at 85%.

| Questions | n | Top 5: before | after | In what the AI reads: before | after |
|---|---|---|---|---|---|
| Independent: by an AI model that had not seen the table, from 40 clauses drawn at random | 40 | 26 | 28 | 30 | 34 |
| Final set: written before the table, by the same author | 40 | 10 | 31 | 17 | 35 |

- The first row is the fair test, and its gain is modest; a few questions can be chance. The final set flatters the table, because its author also wrote the table. `python eval/everyday.py` repeats the final set and the two sets the table was built on; the independent run is on the branch `try-hybrid-search`.
- Tried and left out: a small embedding model (top 5 rose from 9 to 15 of 40 on one everyday set, stayed at 11 of 24 on a fresh one, and fell from 3 to 1 of 14 in Hinglish), and rewording by a free AI model (31 of 40 in the top 5 and 33 in what the AI reads on the independent questions, for 0.4 s and one more Groq request).
- These numbers are about search, not final answers. The 53 scenario questions were run once with real AI models after this change: 110 of 110, as before it.

## Your own tests

None of these needs a key except the last two.

| Command | What it checks | Result |
|---|---|---|
| `python eval/recall.py` | 20 retrieval questions on every kind of source and the traps: changed rules, wording versions, definitions, media | recall@5 85% |
| `python eval/everyday.py` | everyday questions without and with the word table | table above |
| `python eval/test_all_53.py` | all 53 scenario questions; the 16 AI ones with a stand-in model | 37 of 37 pass without AI; 439 stand-in checks, 0 failed |
| `python eval/test_count_wordings.py` | everyday wordings and typos of count questions, each asked by three roles; rule questions must still reach the documents | 76 of 76 (49 of them written before the fix) |
| `python eval/test_ai.py` | time limit, busy and broken models, saved answers, short answers, sources | 14 of 14 |
| `python eval/test_all_records.py` | every claim, policy and garage, with the right answers worked out separately from the CSV files; fraud flags, other people's data and all five demo logins (24 December) | all pass |
| `python eval/test_versions.py` | 198 questions about the rules that changed between wordings 3, 4 and 5, with start dates written in many ways and the boundary days; a stand-in model | 198 of 198 |
| `python eval/test_labels.py` | withdrawn, replaced and overridden limits; endorsement and rate card dates | pass |
| `python eval/test_counts.py` | "how many claims" in different wordings, dates and roles | 20 of 20 |
| `python eval/test_login.py` | the demo login: each account sees only what its role may, changed or old cookies are refused, and `POST /ask` still works without a login | 26 of 26 |
| `python eval/test_data_issues.py` | wording versions, drafts, planted orders, warnings for staff, 815 stored amounts | 11 of 11 |
| `python tools/run_local.py` | the 53 scenario questions without a server | needs a key for the 16 AI questions |
| `python eval/model_matrix.py` | the 16 AI questions on each Groq model; `--compare` adds Gemini and OpenRouter | needs keys; 16 of 16 on five models (table below) |

## One improvement you measured

| What you changed | Points before | Points after | Kept? |
|---|---|---|---|
| Cross-reference following + authority labels in the prompt + adding the excerpt that contains the answer's figure to the sources | 47 of 53 questions | 51 of 53 questions | Yes |

Speed, measured separately on 22 December, on one laptop:

| What changed | Average time of the 16 AI answers before | After | Kept? |
|---|---|---|---|
| Three Groq models taking turns, instead of one Groq model backed by OpenRouter | 8.6 s | 2.4 s (2.3 s in the last run without Gemini) | Yes |
| Gemini asked when Groq is at its limit, instead of waiting for Groq (23 December, one run each) | 2.3 s | 1.3 s | Yes |

**Models compared, 23 December 2026, one laptop:** `python eval/model_matrix.py --compare` asked each model the same 16 AI questions and scored them with the official key.

| Provider | Model | Right | Middle time | Average | Slowest |
|---|---|---|---|---|---|
| Groq | gpt-oss-120b | 16 of 16 | 0.4 s | 0.7 s | 4.3 s |
| Groq | qwen3.8-27b | 16 of 16 | 0.5 s | 0.9 s | 4.2 s |
| Groq | gpt-oss-20b | 16 of 16 | 0.6 s | 0.9 s | 4.5 s |
| Gemini | gemini-3.5-flash-lite | 16 of 16 | 2.0 s | 2.9 s | 12.4 s |
| Gemini | gemini-3.8-flash | no reply to the 3 questions asked | - | - | - |
| OpenRouter | nemotron-3.5-super-vl:free | 16 of 16 | 10.3 s | 11.8 s | 25.4 s |

So the order is Groq, then Gemini (`gemini-3.5-flash-lite`), then OpenRouter. The test spaces the questions out to stay inside the free limits, so it shows each model's own speed, not a busy full run. It is one run. `gemini-3.8-flash` was stopped after three failures and is not used. The full 53-question run with this order is described below.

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
- Local run after that cross-check (22 December 2026, 7:39 PM India time): 110 of 110, D2 and F5 included. All 16 AI answers came from free Groq models (6 gpt-oss-120b, 5 qwen3.8-27b, 5 gpt-oss-20b). Middle time 0.88 s, average 2.3 s; 12 of 16 took 1.2 s or less, and the slowest 9.8 s. The slow ones came with Groq's per-minute limit, which turned away 10 tries. This is one run on one computer; the live site was not scored with this version.
- Local run with Gemini in the order (23 December 2026, 7:36 AM India time): 110 of 110, all 53 questions in 22 s. Groq answered 13 of the 16 AI questions (4 gpt-oss-120b, 4 qwen3.8-27b, 5 gpt-oss-20b). Gemini answered the last three, F5, F6 and F7, when Groq was at its limit. OpenRouter was not needed. Middle time 0.76 s, average 1.3 s, slowest 4.3 s; Groq turned away 6 tries. This is one run on one computer; the live site was not scored with this version.
- Local run with the table of everyday words (23 December 2026, about 8:20 AM India time): 110 of 110, all 53 questions in 20 s. Groq answered 13 of the 16 AI questions (4 gpt-oss-120b, 4 qwen3.8-27b, 5 gpt-oss-20b) and Gemini the last three, F5, F6 and F7. OpenRouter was not needed. Middle time 0.66 s, average 1.1 s, slowest 3.6 s; Groq turned away 4 tries. The table was not made for speed, so the small difference from the run before is probably chance. This is one run on one computer.
- Live run of the same version (23 December 2026, about 8:30 AM India time, against https://fde-academy-hackathon-ragnarok-livid.vercel.app/ask): 110 of 110, all 53 questions in 51 s. The 16 AI answers took 1.1 to 5.0 s, middle 2.5 s, average 2.4 s. The other 37 took about 0.3 s each, 0.42 s at most; on the laptop they take about 0.01 to 0.05 s, so most of that is probably the trip over the internet. The runner measures these times from the laptop. It does not show which model answered, so that was not recorded for this run. It is one run.
- Live run with the demo login and the typo fix (23 December 2026, about 9:15 AM India time): 110 of 110. 50 of the 53 answers took under 3 s. F5, F6 and F7, near the end of the run, took 11 to 17 s. The cause was not checked; it may be the free models' limits a minute.
- Questions asked one at a time on the same laptop, as a person would: two reworded document questions took 0.9 s and 1.0 s, both on gpt-oss-120b at the first try, and a repeated question took 0.01 s from the saved answers. Three reworded questions (the most Engine Protect pays, a tyre with Nil Depreciation, a collision claim from pictures) were all answered correctly.
- The questions land on different models in each run, so one run can miss a weak model. `python eval/model_matrix.py` asks all 16 AI questions on each model separately; the results of 23 December are in the table above, with no miss on the five models that replied.
- Which model answered, time, tries, tokens and cost: recorded for each question in `app/logs/answers.jsonl` (not in GitHub). `python tools/ai_report.py --last 53` prints the tables after a full run.
- Index build: 3 seconds on a cloud machine and about 20 on the first laptop run, then loaded from the cache.
