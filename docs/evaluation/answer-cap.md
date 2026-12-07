# Answer-cap truncation measurement

- Run (UTC): 2026-12-07T16:32:19+00:00
- Mode: `offline-local` (no LLM provider, no network, no web fallback)
- Cap under test: 700 characters (`MAX_ANSWER_CHARS`)
- Corpus: 8 synthetic healthcare policy documents
- Gold set: 40 RAG questions

## Local production answers

| Metric | Value |
|---|---:|
| Answers over 700 chars | 0/40 (0.000) |
| Truncated again by the 700-char cap | 0/40 (0.000) |
| Mean local answer length | 172.9 chars |
| Max local answer length | 319 chars |
| Answers containing ≥80% of the labeled evidence tokens | 34/40 (0.850) |

Local extractive answers never reach the 700-character cap in this run, so the cap truncates **0%** of local answers. That is expected: `extractive_answer` already prefers one or two short sentences and cleans at 420 characters. The missing-evidence count is a retrieval/answer-selection issue, not a cap issue.

## Verbose-output stress test

| Metric | Value |
|---|---:|
| Context-dump candidates over 700 chars | 40/40 (1.000) |
| Gold fact present before cap but lost after cap | 10/40 (0.250) |
| Gold fact present after cap | 30/40 |

This stress test joins the top-5 retrieved chunks into one long candidate and applies the same `clean_answer` cap. It is **not** a live-LLM run and should not be quoted as observed provider behavior. It shows the risk if a provider returns a long answer with the important fact late: the cap can remove it.

### Facts lost in the stress test

| Question | Evidence lost | Candidate chars |
|---|---|---:|
| When is PET/CT covered for initial cancer staging? | PET/CT for initial staging is covered when the member has a newly diagnosed malignancy and the result will determine whether curative-intent treatment is appropriate. | 3537 |
| What is the decision deadline for an expedited appeal? | The plan decides an expedited appeal within 72 hours. | 3055 |
| What step therapy is required before a GLP-1 is covered for type 2 diabetes? | GLP-1 receptor agonists are covered for type 2 diabetes after a 90-day trial of metformin or another preferred first-line therapy, unless metformin is contraindicated. | 3649 |
| What is the copayment for a preferred insulin pump? | Preferred insulin pumps have a 75 dollar copayment. | 3525 |
| What is the copay for behavioral health telehealth visits? | Behavioral health telehealth visits have a 0 dollar copayment for the first 20 visits each year. | 3624 |
| How often is a screening colonoscopy covered? | A screening colonoscopy is covered every 10 years, and a stool-based test is covered annually. | 3829 |
| Do ACIP vaccines have cost sharing? | Advisory Committee on Immunization Practices vaccines are covered with no cost sharing when received from an in-network provider. | 3718 |
| What is the cost sharing for in-network preventive services? | In-network preventive services are covered at 100 percent with no deductible. | 3254 |
| Is the crisis line available 24 hours a day? | The plan's crisis line is available 24 hours a day, 7 days a week. | 3039 |
| How long is postpartum care covered after delivery? | Postpartum care is covered for 12 months after delivery, including at least one comprehensive postpartum visit within 12 weeks. | 4034 |

## Local answers missing the labeled evidence

These are not cap truncations; the extractor chose a different sentence or the evidence spans more than the selected sentence. They are listed so the cap result is not confused with answer completeness.

| Question | Gold source | Local answer |
|---|---|---|
| What is the turnaround time for an urgent cardiac MRI review? | cardiac-prior-auth.md | Urgent status requires documentation of an immediate threat to the member's health. Cardiac MRI is approved when the member has persistent cardiac symptoms after at least 6 weeks of guideline-directed conservative therapy, or when a prior echocardiogram is inconclusive and the MRI will change management. |
| When is PET/CT covered for initial cancer staging? | oncology-prior-auth.md | Colorectal cancer screening is covered starting at age 45. A screening colonoscopy is covered every 10 years, and a stool-based test is covered annually. |
| How many days does a provider have to file a clean claim? | claims-appeals.md | Clean claims are paid within 30 calendar days. A claim that is not paid or denied within 30 calendar days accrues simple interest at the rate required by state law. |
| When must a formal first-level appeal be filed? | claims-appeals.md | The first-level appeal is decided within 30 calendar days, and an expedited appeal is decided within 72 hours. |
| What prior authorization criteria apply to insulin pumps? | pharmacy-formulary.md | Insulin pump therapy requires prior authorization. |
| When is video required for a telehealth visit? | telehealth-policy.md | A telehealth visit cannot be used to satisfy a prior authorization requirement that explicitly requires an in-person evaluation. |

## Reproduce

```bash
python scripts/eval_answer_cap.py
```

Live-LLM truncation still needs a separate run with a configured provider and `WEB_FALLBACK=false`; I did not claim a live percentage without provider keys.
