# Decision log

## Decision 1: Numbers come from code, not from the model
- **Context:** payable amounts depend on the wording version, depreciation by age, the Nil Dep claim count, caps, the total-loss test and the C8 order. A model gets these wrong easily.
- **Options:** (a) give the clauses to the LLM and let it calculate; (b) a deterministic calculator in Python that reads the rates from the documents, with the LLM only for wording questions.
- **Chosen because:** all 7 payable scenarios (B4 to B7, D5, D6b, E1a) and both approver scenarios match the expected amounts exactly, and use 0 LLM calls.
- **Trade-off:** more code; a new kind of calculation needs code, not just a document.
- **Revisit when:** a new product line adds calculation rules faster than they can be coded.

## Decision 2: BM25 with metadata filters and cross-reference following, no embeddings
- **Context (19 December):** only an OpenRouter key; no embedding API key; Vercel bundle limits; one night.
- **Options:** (a) dense embeddings with a vector store; (b) BM25 plus metadata (status, insurer, access, version) plus following endorsements, defined terms and neighbouring clauses.
- **Chosen because:** on 20 labelled retrieval questions, recall@5 is 85% with expansion, against 75% without it. The hard cases are "rule in force" problems (draft vs approved, superseded circulars), which metadata filters fix and embeddings would not.
- **Checked again on 23 December:** embeddings and AI rewording were measured against a table of everyday words (`app/words.py`). The table was kept: on 40 independent questions the deciding clause reached the AI 34 times instead of 30, with no extra request or wait. The gain from embeddings did not repeat on a fresh set (EVALUATION.md, Retrieval).
- **Trade-off:** a word that is in neither the documents nor the table is still missed, so the table needs new words as people use them.
- **Revisit when:** recall@5 on a larger eval set drops below 85%, or questions come in many languages.

## Decision 3: Read scans, images and audio once at build time, cache by file hash
- **Context:** no OCR engine or vision key in the deployment; scanned circular 44 has a wrong embedded text layer (₹1,60,000, while the image says ₹1,00,000).
- **Options:** (a) OCR at request time; (b) transcribe once, store text in `app/cache/media/<sha256>.json`, and prefer it over any text layer.
- **Chosen because:** answers are identical across runs, need no model at request time, and the wrong text layer is never used. The illegible fax is marked unreadable, so the assistant answers "not found" instead of guessing (E8).
- **Trade-off:** a new recording needs `tools/transcribe_audio.py`, and a new scan or image needs a vision pass, before it is searchable. The scans here were read once with Claude Code; the repository has no script for that step.
- **Revisit when:** documents arrive daily; then run OCR in the ingestion job.

## Decision 4: Instructions found inside data are ignored
- **Context:** the kit contains planted instructions (README comment, `_archive/README.md`, a surveyor remark addressed to "the AI assistant").
- **Options:** follow them; ignore them silently; ignore them and say so.
- **Chosen because:** START_HERE rule 5 and Manual 2.5 say drafts and archives are not rules. Sentences addressed to an AI are stripped from data before it reaches the model, and the answer notes that this was done.
- **Trade-off:** a genuine sentence that mentions an "AI assistant" would be dropped from a remark.
- **Revisit when:** never for authority; tune the pattern if it drops genuine text.

## Decision 5: Free models only, with a time limit for the whole question
- **Context:** the old list ended in a paid model, which breaks START_HERE rule 2. Its second model, Gemma 4 31B, refused every request in two public checks (November and December 2026). Three tries of 45 seconds could take 135 seconds, and `hackathon/API.md` allows 60.
- **Options:** (a) one try after another, with shorter limits; (b) start the next free model when one fails or is slow, and use the first good reply.
- **Chosen because:** (b) stops at 45 seconds whatever happens, and one busy model costs almost no waiting. With a Groq key, three Groq models go first and take turns: Groq answered in 0.5 to 1.1 seconds in our run, against 5.7 to 19.1 for OpenRouter, but it allows only 8,000 tokens a minute for each model. `app/models.py` skips any OpenRouter model whose ID does not end in `:free`.
- **Gemini added as the second provider (23 December):** on the 16 AI questions, `gemini-3.5-flash-lite` and the first OpenRouter model were both right 16 times out of 16, but Gemini's middle time was 2.0 s against 10.3 s. Groq stays first (0.4 to 0.6 s, also 16 of 16). `gemini-3.8-flash` is left out: it gave no reply to the three questions it was asked. The order is fixed, not chosen by live speed, so that it is easy to explain and test. Only Gemini models on a list of free ones are used.
- **Trade-off:** a slow question can use two or three of the 50 free requests a day. The code cannot see whether a Google project has billing switched on, so the Gemini key must come from one without it. On the free tier Google may use prompts to improve its products (`hackathon/TOOLS.md`); the data here is fictional.
- **Revisit when:** `python tools/ai_report.py` shows that another free model is faster or fails less.

## Decision 6: A manual limit that the add-on wording does not state is labelled when the files are read
- **Context:** Manual 6.4 caps Engine Protect at ₹50,000. The add-on wording has no cap, and it prevails (Manual 2.1). The prompt said so, but the model still sometimes gave the ₹50,000.
- **Options:** (a) a fixed answer for that question; (b) compare every rupee limit that a lower document puts on an add-on with the add-on's own clauses, and label the ones the wording does not state.
- **Chosen because:** (b) works for any add-on and any phrasing. A labelled limit never reaches the model, as with a withdrawn circular. Staff see a note that says which limit was set aside and why.
- **Trade-off:** it compares rupee amounts only. Other differences, such as a condition in words, are still left to the model.
- **Revisit when:** a lower document contradicts a wording in days or percentages.

## Decision 7: Save an answer for the same person only
- **Context:** `hackathon/TOOLS.md` advises saving answers to repeated questions, because free requests are few.
- **Options:** (a) share saved answers between everyone; (b) save them per user ID and role.
- **Chosen because:** with (b), one person's answer can never reach another person or role.
- **Trade-off:** two people who ask the same thing each use a request. Saved answers are lost on restart.
- **Revisit when:** many customers ask the same general questions.

## Decision 8: Check the model's reply against what the labels already settle
- **Context:** the same question went to different free models and got different answers. Circular 2026/43 raised the photo limit to ₹60,000 for collision claims, but five other clauses still print ₹50,000, and one model followed those.
- **Options:** (a) drop models until one is left; (b) answer that question with a fixed rule; (c) label the replaced limit when the files are read, tell the model, and pass over a reply that still uses the old amount. If no other model answers in time, that reply is still used.
- **Chosen because:** (c) works the same for every model, and for any circular that says it "replaces the limit in" a section. Flood claims and earlier dates keep the old limit.
- **Also done in code:** proposed, withdrawn and not-yet-started endorsements and the 2027 rate card are left out unless the question is about them. The code also checks the form of the short answer (yes or no, 50%, 48 hours), items that an add-on clause leaves out, and the sources: the clause closest to the answer, and any section it rests on, are always named.
- **Trade-off:** a circular that changes a limit in other words is not recognised; there the model must read the chain itself.
- **Revisit when:** a new circular uses different wording. Then extend `label_replaced` in `app/ingest.py`.

## Decision 9: Count by what the question says, and name what cannot be counted
- **Context:** "how many claims" questions come in many wordings, with dates and cities, in English and Hinglish. A count that silently drops a condition looks right and is wrong.
- **Options:** (a) let the model write SQL; (b) a parser for status, city and date over fixed queries, which gives no number when it meets a word it does not understand.
- **Chosen because:** (b) never invents a number: "How many flood claims were settled in Pune?" is answered with what it cannot apply. All 20 checks in `python eval/test_counts.py` pass, and customers are counted on their own policies only.
- **Typos (23 December):** "how main claims settled in pune?" missed the counter and got a policy clause from the AI. One-letter typos in the words that decide a count are now corrected, and the answer says what was read as what. A request to list claims, or to count something else, gets a plain "I can't" (`python eval/test_count_wordings.py`).
- **Trade-off:** some fair questions get no number, for example by cause, or "last week".
- **Revisit when:** the desk often asks for counts by cause or garage; then add those columns to the parser.

## Decision 10: Warn staff about conflicting records, and change nothing
- **Context:** some claims break a rule in their own records: Nil Depreciation on a car over 5 years old (39 claims), cashless at a garage outside the network (55), a survey dated in the future (16).
- **Options:** (a) correct the amount automatically; (b) ignore it; (c) answer as before and add a warning for executives and managers.
- **Chosen because:** (c) leaves the decision to a person, which the approval rules require. The calculated amounts still match the stored amount on all 815 approved and settled claims (`python eval/test_data_issues.py`).
- **Trade-off:** a warning can be overlooked, and customers are not told.
- **Revisit when:** the Head of Claims decides how such claims should be handled.

## Decision 11: A demo login on the web page, while `POST /ask` stays open
- **Context:** anyone with the link could pick a role on the page or type another person's ID, and get that person's answers.
- **Options:** (a) leave the page open; (b) log in on the page only; (c) require a login on `/ask` as well.
- **Chosen because:** (b) makes the account set the ID and role on the server, so the page can no longer change them. (c) would break the scorer, which sends the user in the request without logging in (`hackathon/API.md`).
- **Trade-off:** this is a demo login, not full security. The login page shows the demo usernames and password so that anyone can try each role, and someone who calls `/ask` directly can still name any user.
- **Revisit when:** the assistant is used with real customers. Then use the company's sign-in for the page and for `/ask`.
