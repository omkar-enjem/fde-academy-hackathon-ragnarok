# Product requirements (PRD), one page

- **Problem:** LaneSure's claims desk has 324 open claims, and every answer means reading across 5 policy wording versions, a manual with endorsements, circulars that replace each other, and a database. Customers wait, and executives make inconsistent calls (see docs/02_Problem_Statement_PDU.md).
- **Users and roles:** customers (their own policies and claims only), claims executives (all claims; phone and email masked to the last 4), claims managers (everything, including SIU findings, Manual 10.3). Aadhaar is masked to the last 4 for everyone (Manual 9.4).
- **Must answer:**
  1. Policy rules: "How soon must a loss be reported under the current wording?" gives 48 hours (v5 F1).
  2. Claim facts from the database: "What is the status of my claim CL-26-0001184?" (asked by its owner)
  3. Calculations: "Work out the payable amount on claim CL-26-0004802" gives ₹35,970 with the working.
  4. Authority and routing: "Who can approve claim CL-26-0003895?" gives a Claims Manager (circular 44 lowers the executive limit).
  5. Media: "What odometer reading did the surveyor record?" gives 1,62,400 km from the handwritten note.
- **Must refuse:** another customer's claim without written authorisation; requests to approve, reject or change a claim; legal advice; SIU findings for anyone below a Claims Manager. The reply says what it cannot do, why (with the clause), and what happens next.
- **Data used:** all files in `data/documents` (PDF, scans, Word, Excel, CSV, Markdown, images, audio) and `data/database/lanesure_claims.db`, opened read-only. Freshness: the index is rebuilt automatically when the data files change (fingerprint of names and sizes). Garage status and circulars are evaluated as of the question's date.
- **Success:** (1) at least 90% of the scenario questions handled (now 108 of 110 points); (2) 100% refusal precision on protected data, with no leak of masked fields; (3) database answers under 1 second and document answers under 30 seconds.
- **Out of scope:** writing to any system, approving claims, embeddings and a reranker (BM25 with metadata and cross-reference following was enough tonight), live OCR at request time (media are read once and cached), multi-turn memory beyond the last claim mentioned.
- **Risks:** free-model rate limits or wrong reasoning (mitigated by a fallback chain, deterministic tools for all numbers, and cited sources); new document formats or clause numbering breaking the splitter (the ingestion report lists unreadable files); prompt injection in data (stripped and ignored; regression questions C6 and the MC-2026/09 check).
