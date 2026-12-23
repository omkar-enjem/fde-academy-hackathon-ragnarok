# Product requirements (PRD), one page

- **Problem:** LaneSure's claims desk has 324 open claims, and every answer means reading across 3 policy wording versions in force, a manual with endorsements, circulars that replace each other, and a database. Customers wait, and executives make inconsistent calls (see docs/02_Problem_Statement_PDU.md).
- **Users and roles:** customers (their own policies and claims only), claims executives (all claims; phone and email masked to the last 4), claims managers (everything, including SIU findings, Manual 10.3). Aadhaar is masked to the last 4 for everyone (Manual 9.4).
- **Must answer:**
  1. Policy rules: "How soon must a loss be reported under the current wording?" gives 48 hours (v5 F1).
  2. Claim facts from the database: "What is the status of my claim CL-26-0001184?" (asked by its owner)
  3. Calculations: "Work out the payable amount on claim CL-26-0004802" gives ₹35,970 with the working.
  4. Authority and routing: "Who can approve claim CL-26-0003895?" gives a Claims Manager (circular 44 lowers the executive limit).
  5. Counts: "How many claims from Pune have been settled so far?" gives 78. A condition that cannot be counted, such as "flood", is named instead of ignored.
  6. Media: "What odometer reading did the surveyor record on claim CL-26-0002811?" gives 1,62,400 km from the handwritten note.
- **Must refuse:** another customer's claim without written authorisation; requests to approve, reject or change a claim; legal advice; SIU findings for anyone below a Claims Manager. The reply says what it cannot do, why (with the clause), and what happens next.
- **Must warn:** executives and managers see a warning when a claim's own records conflict (Nil Depreciation on a car over 5 years old, a cashless claim outside the network, a survey dated in the future). Customers do not.
- **Data used:** all files in `data/documents` (PDF, scans, Word, Excel, CSV, Markdown, images, audio) and `data/database/lanesure_claims.db`, opened read-only. Freshness: the index is rebuilt automatically when the data files change (fingerprint of names and sizes). Garage status, circulars and endorsements are applied as of the date in the question, or 18 December 2026, the scenario date, if it gives none.
- **Success:** (1) at least 90% of the scenario questions handled (now 110 of 110 points, live before the changes of 22 and 23 December, and on a laptop with the current version on 23 December; 105 to 110 across the runs of 22 December); (2) 100% refusal precision on protected data, with no leak of masked fields; (3) database answers under 1 second (now 0.05 s at most) and document answers under 30 seconds (now 0.88 s in the middle, 9.8 s at the slowest); no answer waits for AI longer than 45 seconds.
- **Out of scope:** writing to any system, approving claims, embeddings and a reranker (BM25 with metadata and cross-reference following was enough for this data), live OCR at request time (media are read once and cached), multi-turn memory beyond the last claim mentioned.
- **Risks:** free-model rate limits or wrong reasoning (mitigated by a fallback chain, deterministic tools for all numbers, and cited sources); new document formats or clause numbering breaking the splitter (the ingestion report lists unreadable files); prompt injection in data (stripped and ignored; regression questions C6 and the MC-2026/09 check).
