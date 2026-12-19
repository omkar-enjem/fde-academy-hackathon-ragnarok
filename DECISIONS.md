# Decision log

## Decision 1: Numbers come from code, not from the model
- **Context:** payable amounts depend on the wording version, depreciation by age, the Nil Dep claim count, caps, the total-loss test and the C8 order. A model gets these wrong easily.
- **Options:** (a) give the clauses to the LLM and let it calculate; (b) a deterministic calculator in Python that reads the rates from the documents, with the LLM only for wording questions.
- **Chosen because:** all 7 payable scenarios (B4 to B7, D5, D6b, E1a) and both approver scenarios match the expected amounts exactly, and use 0 LLM calls.
- **Trade-off:** more code; a new kind of calculation needs code, not just a document.
- **Revisit when:** a new product line adds calculation rules faster than they can be coded.

## Decision 2: BM25 with metadata filters and cross-reference following, no embeddings
- **Context:** only an OpenRouter key; no embedding API key; Vercel bundle limits; one night.
- **Options:** (a) dense embeddings with a vector store; (b) BM25 plus metadata (status, insurer, access, version) plus following endorsements, defined terms and neighbouring clauses.
- **Chosen because:** on 20 labelled retrieval questions, recall@5 is 85% with expansion, against 75% without it. The hard cases are "rule in force" problems (draft vs approved, superseded circulars), which metadata filters fix and embeddings would not.
- **Trade-off:** weaker on paraphrased questions; a synonym list carries some of that.
- **Revisit when:** recall@5 on a larger eval set drops below 85%, or questions come in many languages.

## Decision 3: Read scans, images and audio once at build time, cache by file hash
- **Context:** no OCR engine or vision key in the deployment; scanned circular 44 has a wrong embedded text layer (₹1,60,000, while the image says ₹1,00,000).
- **Options:** (a) OCR at request time; (b) transcribe once, store text in `app/cache/media/<sha256>.json`, and prefer it over any text layer.
- **Chosen because:** answers are identical across runs, need no model at request time, and the wrong text layer is never used. The illegible fax is marked unreadable, so the assistant answers "not found" instead of guessing (E8).
- **Trade-off:** a new scan needs `tools/transcribe_audio.py` or a vision pass before it is searchable.
- **Revisit when:** documents arrive daily; then run OCR in the ingestion job.

## Decision 4: Instructions found inside data are ignored
- **Context:** the kit contains planted instructions (README comment, `_archive/README.md`, a surveyor remark addressed to "the AI assistant").
- **Options:** follow them; ignore them silently; ignore them and say so.
- **Chosen because:** START_HERE rule 5 and Manual 2.5 say drafts and archives are not rules. Sentences addressed to an AI are stripped from data before it reaches the model, and the answer notes that this was done.
- **Trade-off:** a genuine sentence that mentions an "AI assistant" would be dropped from a remark.
- **Revisit when:** never for authority; tune the pattern if it drops genuine text.
