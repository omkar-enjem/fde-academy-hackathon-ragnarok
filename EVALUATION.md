# Evaluation

## Scorecard

All runs use the official runner and scorer (`tools/runner.py`, `tools/score.py`). Voice (D9) is not in these points; it belongs to the video.

| Date | Where | Version | Points | Misses |
|---|---|---|---|---|
| before 22 December's changes | laptop | first version | 108 of 110 | F2 |
| before 22 December's changes | live Vercel URL, [SCORECARD.md](SCORECARD.md) | first version | **110 of 110** | none |
| 22 December | laptop | three Groq models | 105 of 110 | F2, F7 |
| 22 December | laptop | the same version again | 110 of 110 | none |
| 22 December | laptop | replaced limits and reply check added | 106 of 110 | D2, F5 |
| 22 December, 7:39 PM India time | laptop | after the cross-check of all 53 | 110 of 110 | none |
| 23 December, 7:36 AM India time | laptop | current version, Gemini added after Groq | **110 of 110** | none |

The current version is not on the live site yet, so SCORECARD.md still shows the first version.

Scores move between runs because free models word 16 of the 53 answers. The other 37 (claims, payable amounts, approvers, garages, counts, refusals, media) come from code and are the same in every run. The fixes after each miss are described under "Anything else you measured". One full score is good evidence, not proof that every later run will match it.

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

**Change tried and not adopted: search by meaning (23 December, branch `try-hybrid-search`).** Hybrid search joins the keyword list with a list ranked by a small embedding model (all-MiniLM-L6-v2, on the server, no key), by reciprocal rank fusion. The status, role and date filters run first, as today. Settings were chosen on the 20 original questions only; the other questions were written before they were first run. After the 48 reworded ones, a second way of combining the lists was tried and was no better. The fresh 30 were then run once.

| Questions | n | Deciding clause in top 5: keyword | hybrid | Anywhere in the excerpts the AI reads: keyword | hybrid |
|---|---|---|---|---|---|
| Original | 20 | 17 | 17 | 18 | 20 |
| Everyday words, first set | 40 | 9 | 15 | 15 | 22 |
| Everyday words, fresh set | 24 | 11 | 11 | 15 | 14 |
| Hinglish, both sets | 14 | 3 | 1 | 7 | 6 |

- Cost: start-up went from about 1.3 to 1.7 s and search from about 15 to 21 ms (one processor, cloud machine, not Vercel). Installed packages grew from about 160 to 290 MB, plus 24 MB of model files; Vercel allows 500 MB for Python.
- The gain on the first set did not repeat on the fresh set, and Hinglish got slightly worse, so it is switched off.
- The larger finding is about today's search: in everyday words it puts the clause in the top 5 for 20 of 64 questions (31%), against 85% on the original 20, whose wording is close to the documents.
- Limits: one person wrote the questions and the expected clauses, and no AI model was asked, so this measures search and not final answers. Run it with `python tools/build_meaning.py`, then `python eval/hybrid.py`.

**Everyday words: a word table, and rewording by an AI model (23 December, run on the laptop with Groq).** The table (`app/words.py`) puts the printed word next to the everyday one, such as "influence alcohol" next to "drunk", and drops filler words. Rewording asks a free model to put a question into the documents' words, only when it has a word that no document prints (67 of these 80).

| Questions | n | Top 5: today | table | AI | both | In what the AI reads: today | table | AI | both |
|---|---|---|---|---|---|---|---|---|---|
| Independent, English | 30 | 17 | 19 | 22 | 21 | 20 | 24 | 23 | 23 |
| Independent, Hinglish | 10 | 9 | 9 | 9 | 9 | 10 | 10 | 10 | 10 |
| Final set, English | 30 | 8 | 24 | 12 | 17 | 13 | 26 | 15 | 20 |
| Final set, Hinglish | 10 | 2 | 7 | 4 | 7 | 4 | 9 | 6 | 7 |

- The independent questions are the fair test: an AI model that had not seen the table wrote them from 40 clauses drawn at random. There the gain is modest: 30 to 34 of 40 in what the AI reads, 26 to 28 in the top 5. Differences of a few questions can be chance.
- The final set flatters the table. It was written before the table, but by the same author, so words from the questions are in the table.
- Rewording added 0.4 s (middle) to 0.7 s (slowest) and one Groq request for each reworded question. It was a little better in the top 5 (31 of 40) and no better in what the AI reads (33). Both together were no better than one.
- Recommended: the table alone, because it adds no request and no wait. This measures search, not the final answers. Command: `python eval/reword_test.py` (`--no-ai` needs no key).

## Your own tests

None of these needs a key except the last two.

| Command | What it checks | Result |
|---|---|---|
| `python eval/recall.py` | 20 retrieval questions on every kind of source and the traps: changed rules, wording versions, definitions, media | recall@5 85% |
| `python eval/test_all_53.py` | all 53 scenario questions; the 16 AI ones with a stand-in model | 37 of 37 pass without AI; 439 stand-in checks, 0 failed |
| `python eval/test_ai.py` | time limit, busy and broken models, saved answers, short answers, sources | 14 of 14 |
| `python eval/test_labels.py` | withdrawn, replaced and overridden limits; endorsement and rate card dates | pass |
| `python eval/test_counts.py` | "how many claims" in different wordings, dates and roles | 20 of 20 |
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
- Local run after that cross-check (22 December 2026, 7:39 PM India time): 110 of 110, D2 and F5 included. All 16 AI answers came from free Groq models (6 gpt-oss-120b, 5 qwen3.8-27b, 5 gpt-oss-20b). Middle time 0.88 s, average 2.3 s; 12 of 16 took 1.2 s or less, and the slowest 9.8 s. The slow ones came with Groq's per-minute limit, which turned away 10 tries. This is one run on one computer; the live site has not been scored with this version.
- Local run with Gemini in the order (23 December 2026, 7:36 AM India time): 110 of 110, all 53 questions in 22 s. Groq answered 13 of the 16 AI questions (4 gpt-oss-120b, 4 qwen3.8-27b, 5 gpt-oss-20b). Gemini answered the last three, F5, F6 and F7, when Groq was at its limit. OpenRouter was not needed. Middle time 0.76 s, average 1.3 s, slowest 4.3 s; Groq turned away 6 tries. This is one run on one computer; the live site has not been scored with this version.
- Questions asked one at a time on the same laptop, as a person would: two reworded document questions took 0.9 s and 1.0 s, both on gpt-oss-120b at the first try, and a repeated question took 0.01 s from the saved answers. Three reworded questions (the most Engine Protect pays, a tyre with Nil Depreciation, a collision claim from pictures) were all answered correctly.
- The questions land on different models in each run, so one run can miss a weak model. `python eval/model_matrix.py` asks all 16 AI questions on each model separately; the results of 23 December are in the table above, with no miss on the five models that replied.
- Which model answered, time, tries, tokens and cost: recorded for each question in `app/logs/answers.jsonl` (not in GitHub). `python tools/ai_report.py --last 53` prints the tables after a full run.
- Index build: 3 seconds on a cloud machine and about 20 on the first laptop run, then loaded from the cache.
