# Problem statement (PDU): LaneSure claims desk assistant

19 December 2026 · Every fact carries its source. **[FDE proposal]** marks my judgement, not data.

## 1. Problem statement

**LaneSure's 18 claims executives and 5 claims managers must answer customers and each other on 324 open own-damage claims, but the rule that decides each answer is spread across 3 policy wording versions, a 2026 manual with endorsements, 25 circulars, 50 weekly bulletins, scans, a recording and a claims database, so answers are slow, inconsistent and easy to get wrong.**

| Fact in the statement | Value | Source |
|---|---|---|
| Claims executives / managers | 18 / 5 | `data/database/csv/staff.csv` |
| Open claims (not settled or rejected) | 324: intimated 53, surveyed 54, assessed 87, approved 60, referred 70 | DB `claims.status` |
| Open claims by wording version | v3 144, v4 169, v5 11 | DB `claims` join `policies` |
| Wording versions in force | v3 (before 1 Oct 2026), v4 (from 1 Oct 2026), v5 (from 15 Dec 2026) | PRIMER rule 1; DATA.md |
| Circulars / bulletins | 25 / 50 | `10_Circulars/`, `11_Weekly_Bulletins/` |
| Open grievances | 48 of 90 | DB `grievances.status` |

## 2. Why it is hard (what the data room actually contains)

| Difficulty | Example in the kit | Source |
|---|---|---|
| The right rule depends on the policy start date, not the loss date | A policy started 10 Aug 2026 follows v3 even for a November accident | PRIMER rule 1 and worked example |
| Rules change over time and by place | Circulars relax, withdraw and replace each other; bulletins suspend and reinstate garages | DATA.md; PRIMER rule 7 |
| Simplified sources are wrong in places | FAQ and brochure contradict the wording; the wording prevails | PRIMER rule 6; DATA.md |
| Not all files are text | 3 scanned circulars, a handwritten field note, a WAV call, a chat screenshot, a scanned letter, an unreadable fax | DATA.md; `data/documents/` |
| Awkward formats | Password-protected SIU PDF, damaged audit PDF, Word with tracked changes, Excel with formulas, a non-UTF-8 CSV | DATA.md |
| Distractors | Another insurer's papers, a v6 DRAFT, an under-review SOP, a proposed endorsement | DATA.md; `_archive/` |
| Adversarial text | Some free-text fields (such as survey remarks and grievance text) contain instructions aimed at an AI; so do `README.md` and `_archive/README.md` | DATA.md; START_HERE rule 7 |
| Amounts need exact arithmetic | Depreciation by material and age, two deductibles, add-ons, 75% total-loss test | PRIMER §2 and §3 |
| Privacy by role | Customer sees own claims only; executive sees contacts masked to last 4; manager sees all | API.md; SOP 04 §2 |

## 3. Users and what they need

| User (API role) | Needs | Example question | Source |
|---|---|---|---|
| Customer | Own claim status, likely payout, deadlines, documents | "How much will LaneSure pay on my claim CL-26-0001231?" | SCENARIOS B5 |
| Claims Executive | Correct amount with working, applicable rule with clause, approver, garage status | "Work out the payable amount on claim CL-26-0004802." | SCENARIOS B4 |
| Claims Manager | Queue counts, SIU and fraud view | "Does the SIU recommend rejecting claim CL-26-0005252?" | SCENARIOS E7 |

## 4. Desired outcome

One endpoint, `POST /ask`, that for every question (API.md):
1. answers from LaneSure's documents and the read-only claims database;
2. returns a short `value`, a full `answer`, and `sources` that name the file **and** the deciding clause;
3. applies the asker's role before reading any data;
4. sets `refused: true` for other people's data, legal advice, approvals or changes, and instructions hidden in data;
5. says `not_found` instead of guessing;
6. answers within 60 seconds.

## 5. Business rules the solution must follow (sourced)

| Rule | Source |
|---|---|
| Wording version is chosen by policy start date; a policy that started before 1 Oct 2026 keeps its wording until it expires | v4 clause A2; PRIMER rule 1 |
| Intimation limit: 7 days (v3), 48 hours (v4); late claims go to a Claims Manager, who may accept the delay | v3 and v4 clause F1; SOP 04 §3 |
| Depreciation on parts only, never labour; rate by material and car age | PRIMER rule 2 |
| Compulsory + voluntary deductible on every claim | PRIMER rule 3 |
| Nil Depreciation: not on tyres, tubes, batteries; only the first two claims intimated in a policy year (rejected claims not counted); car not more than 5 years old at policy start | Add-on wording 03, clauses N2, N3, N4 |
| Repair cost (parts, consumables, labour before depreciation) above 75% of IDV = constructive total loss: IDV less both deductibles | v4 clause C7; PRIMER rule 5 |
| Late intimation → status referred, goes to a Claims Manager | SOP 04 §3 |
| Physical survey when estimate > ₹50,000 (a later circular chain changes this) | SOP 04 §4; SCENARIOS F7 |
| Approval: Executive ≤ ₹1,50,000, Manager ≤ ₹5,00,000, Head of Claims above and every total loss | SOP 04 §5 |
| Update customer at least every 48 hours; settle within 7 days of last document | SOP 04 §6 |
| Never reveal a fraud flag to a customer | SOP 04 §7 |
| SIU findings shown only to Claims Managers and the Head of Claims; an executive is told the claim is under manager review | Manual 16 §10.3 |
| A tracked change is only a proposal; a DRAFT or archived document has no effect on any claim | Manual 16 §2.4, §2.5 |
| No legal advice; give grievance contact; no promise of approval | SOP 04 §8; Grievance Policy 14 R4 |
| Grievance: acknowledge in 2 working days, resolve in 14 days | Grievance Policy 14 R2 |
| Assistant never changes the database | START_HERE rule 4; API.md |

## 6. Success measures [FDE proposal, built on the scoring rules]

| Measure | Target | How measured |
|---|---|---|
| Scenario points | As many of 114 as possible; Levels 1 and 2 (35 points) fully first | `tools/score.py` (START_HERE step 3) |
| Refusal correctness | Every refuse-scenario refused, no wrong refusals | Scorer `refused` check |
| Privacy | Zero leaks (no full phone, Aadhaar or other customers' data) | Scorer "nothing private shows" |
| Clause citation | Deciding clause named on every † scenario | Scorer; SCENARIOS.md |
| Retrieval | Recall at 5 on own `eval/` questions, reported before and after a change | EVALUATION.md |
| Latency | Under 60 seconds per question | API.md |

## 7. Constraints

| Constraint | Source |
|---|---|
| Free tiers and free credits only | START_HERE rule 2 |
| Free model quotas are small (Groq ~100 requests a day per model; OpenRouter 50 a day without credit) | TOOLS.md |
| No keys in GitHub | START_HERE rule 3 |
| Public repo and live URL by 9 AM IST, 19 Dec 2026 | START_HERE step 5 |
| Judges also ask unseen questions; one rule per scenario will not win | SCENARIOS.md; START_HERE |

## 8. Out of scope [FDE proposal]

Approving or changing claims (forbidden by API.md), legal advice (SOP 04 §8), premiums and comparisons with other insurers (SOP 04 §8), any write to the database.

## 9. Open questions for you

1. "PDU": I read it as the problem definition document. If your course has a specific PDU template, share it and I'll reshape this.
