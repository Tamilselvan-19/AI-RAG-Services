# Failure analysis

These are concrete failures from the measured runs in this repository, not hypothetical examples. Retrieval failures come from `docs/evaluation/retrieval.md`, `docs/evaluation/chunking.md`, and `docs/evaluation/retrieval-methods.md`. Local-answer failures come from the extractive answers in `docs/evaluation/answer-cap.md`. Route and OCR failures come from `docs/evaluation/threshold-sweep.md` and `docs/evaluation/ocr.md`.

The short version: retrieval at the final 120-word chunk size is perfect on this small synthetic gold set, but the local extractive answerer still chooses the wrong sentence in 6/40 RAG cases. That distinction mattered more than the aggregate retrieval score.

## 1. Route false positive: a general question routed to retrieval

- **Question:** “Who was the first person on the Moon?”
- **Gold route:** `DIRECT_LLM`
- **Retrieved:** a healthcare chunk with 0.67 content-word coverage and TF-IDF cosine 0.141.
- **Wrong behavior:** predicted `RAG_QUERY` with reason “strong content coverage 0.67, semantic score 0.141”.
- **Why it failed:** the classifier’s coverage shortcut (`coverage >= 0.50` and cosine `>= 0.05`) runs before the general-pattern rules, so a few shared words (`who`, `first`, `person`) in an unrelated policy chunk can override an obviously general question.
- **Change made:** swept cosine floors 0.00–0.50 and coverage floors 0.30–0.90. The current 0.20/0.50 setting scores RAG precision 0.976, recall 1.000, accuracy 0.980. The best grid point on these 50 labels was 0.10/0.70 with F1 1.000.
- **Did it work?** Partly. I left 0.20/0.50 in place because tuning to the only 10 direct examples would overfit this gold set. This remains the one route error at the shipped setting; the full sweep and precision/recall plot are in `docs/evaluation/threshold-sweep.md`.

## 2. Old 60-word chunks put the wrong telehealth policy first (copay)

- **Question:** “What is the copay for behavioral health telehealth visits?”
- **Gold source:** `telehealth-policy.md`
- **Retrieved at 60/12:** `behavioral-health.md` first, `telehealth-policy.md` second. Source rank 2; evidence still appeared in the top 5.
- **Why it failed:** both policies discuss behavioral-health telehealth, and the 60-word chunks blurred the boundary. The behavioral-health chunk matched the question words slightly better than the chunk containing the 0-dollar copay sentence.
- **Change made:** ran the chunk grid (30/60/120/200 words, with and without 12-word overlap) and changed the production default from 60/12 to 120/12.
- **Did it work?** Yes on this gold set. At 120/12 the same question’s local answer is: “Telehealth visits have the same copayment and coinsurance as equivalent in-person services. Behavioral health telehealth visits have a 0 dollar copayment for the first 20 visits each year.”

## 3. Old 60-word chunks also misranked routine telehealth timing

- **Question:** “How quickly must a routine telehealth appointment be offered?”
- **Gold source:** `telehealth-policy.md`
- **Retrieved at 60/12:** `behavioral-health.md` first, `telehealth-policy.md` second.
- **Why it failed:** the behavioral-health document also contains access-time language, so short chunks made the two policies hard to separate.
- **Change made:** same chunk-size experiment as above; no query-specific patch.
- **Did it work?** Yes on this gold set. At 120/12, TF-IDF Recall@1 is 1.000 and the extractor returns the 10-business-day sentence.

## 4. Dense MiniLM confused germline testing with maternal genetic counseling

- **Question:** “What is required before germline genetic testing?”
- **Gold source:** `oncology-prior-auth.md`
- **Retrieved by dense MiniLM:** `maternal-care.md` first, `oncology-prior-auth.md` second.
- **Why it failed:** semantically, “genetic counseling” in maternal care is close to the oncology germline-testing requirement, even though the required action is in a different policy.
- **Change made:** none in production. Dense retrieval was kept as an experiment because production TF-IDF already scored Recall@1 1.000 at 120/12.
- **Did it work?** The hybrid RRF experiment fixed this ranking, but dense alone scored Recall@1 0.925, MRR 0.963. I did not adopt dense-only retrieval.

## 5. Dense MiniLM confused crisis-line availability with telehealth availability

- **Questions:** “How quickly must an urgent behavioral health appointment be offered?” and “Is the crisis line available 24 hours a day?”
- **Gold source:** `behavioral-health.md`
- **Retrieved by dense MiniLM:** `telehealth-policy.md` first, `behavioral-health.md` second for both.
- **Why it failed:** both documents describe 24/7 access and urgent appointments, so embedding similarity preferred the telehealth chunk.
- **Change made:** none in production; hybrid RRF was tested as the alternative.
- **Did it work?** Hybrid RRF fixed both rankings and tied TF-IDF at Recall@1 1.000. Dense-only was not adopted.

## 6. The cross-encoder reranker made hybrid retrieval worse

- **Questions:** the same two behavioral-health access questions as failure 5.
- **Gold source:** `behavioral-health.md`
- **Retrieved by hybrid + `Xenova/ms-marco-MiniLM-L-6-v2`:** `telehealth-policy.md` first, `behavioral-health.md` second.
- **Why it failed:** the MS MARCO cross-encoder preferred the telehealth availability phrasing over the behavioral-health crisis/access sentences. Adding the reranker dropped Recall@1 from hybrid’s 1.000 to 0.950.
- **Change made:** none; the reranker was not adopted.
- **Did it work?** No. This is a useful negative result: on this policy corpus, the small cross-encoder hurt top-1 ranking despite being the most “modern” component in the comparison.

## 7. Extractor answered with a document title and Policy ID

- **Question (pre-fix run):** “Who reviews oncology prior authorization requests?”
- **Gold source:** `oncology-prior-auth.md`
- **Retrieved:** the correct oncology chunk was in the top results.
- **Wrong local answer:** “Oncology Prior Authorization and Site-of-Service Policy Policy ID: HC-ONC-022.”
- **Why it failed:** the chunker flattens Markdown headings into the body text. The title/policy-ID fragment contains the query words (“oncology”, “prior”, “authorization”), so sentence selection treated furniture as an answer.
- **Change made:** `_candidate_sentences` now removes Policy ID/effective-date/applies-to furniture and strips flattened heading prefixes while keeping the following body sentence.
- **Did it work?** Yes for this failure. The current answer is: “Oncology prior authorization is delegated to Carelon Medical Benefits Management. Carelon reviews chemotherapy regimens, radiation therapy, advanced imaging, and selected genetic tests.” A broader first attempt that discarded every heading-containing fragment dropped evidence-present from 33/40 to 18/40 and was reverted; the final strip-and-keep-body version is 34/40.

## 8. Extractor chose a preventive-care sentence for a PET/CT question

- **Question:** “When is PET/CT covered for initial cancer staging?”
- **Gold source:** `oncology-prior-auth.md`; evidence: “PET/CT for initial staging is covered when the member has a newly diagnosed malignancy…”
- **Retrieved:** oncology chunks ranked first/second by source; a preventive-care chunk was also in the top 5.
- **Wrong local answer:** “Colorectal cancer screening is covered starting at age 45. A screening colonoscopy is covered every 10 years, and a stool-based test is covered annually.”
- **Why it failed:** retrieval put the right document first, but answer selection scores sentences across all top-5 chunks. The preventive-care sentences share “covered” and have numbers, while the PET/CT evidence is split across the chunk boundary (“…is covered when…” begins the next chunk in one ranking view).
- **Change made:** heading stripping did not fix this case; no further sentence-selection change was shipped.
- **Did it work?** No. This remains one of the 6/40 local cases missing the labeled evidence at the final setting. It is the clearest example that good source ranking does not guarantee a good extractive answer.

## 9. Extractor confused appeal filing deadline with appeal decision deadline

- **Question:** “When must a formal first-level appeal be filed?”
- **Gold source:** `claims-appeals.md`; evidence: “A formal first-level appeal must be filed within 60 calendar days of the denial.”
- **Retrieved:** `claims-appeals.md` chunks at ranks 1–2 by source.
- **Wrong local answer:** “The first-level appeal is decided within 30 calendar days, and an expedited appeal is decided within 72 hours.”
- **Why it failed:** both sentences contain “first-level appeal”, “within”, and a number. The question asks for a filing deadline, but the extractor has no verb-role distinction between *filed within 60 days* and *decided within 30 days*.
- **Change made:** heading stripping fixed the related claim-03 case, and numeric-question detection was broadened, but claim-02 still fails.
- **Did it work?** No. This needs either better sentence scoring (for example, rewarding the queried verb phrase “must be filed”) or a generative answerer; I did not add a one-off rule for this question.

## 10. Extractor returned the topic sentence instead of the insulin-pump criteria

- **Question:** “What prior authorization criteria apply to insulin pumps?”
- **Gold source:** `pharmacy-formulary.md`; evidence lists diabetes type, A1c above 7.5 percent, and diabetes education.
- **Retrieved:** the correct pharmacy chunk ranked first by source.
- **Wrong local answer:** “Insulin pump therapy requires prior authorization.”
- **Why it failed:** the first body sentence repeats the exact query words (“insulin pump”, “prior authorization”). The criteria sentence begins “The request must document…”, which has less lexical overlap with the question even though it contains the answer.
- **Change made:** heading stripping removed the heading fragment, but the extractor still prefers the high-overlap topic sentence.
- **Did it work?** No. This is still missing evidence in the final local run. A list-aware or definition-aware selector would be needed; the current 1–2 sentence extractor is biased toward the sentence that restates the question.

## 11. Scanned PDF silently produced empty text; OCR then missed a digit

- **Input:** generated image-only PDFs with known healthcare sentences and no text layer.
- **Baseline behavior:** `pypdf` returned 0 characters on all 3 pages. Before the fix, ingestion would have accepted that as an empty document instead of failing loudly.
- **Change made:** `file_ingest` now treats very short PDF text as a scanned-PDF signal and falls back to PyMuPDF rendering plus RapidOCR. Without the optional OCR extras, upload fails with an explicit install message rather than ingesting empty text.
- **Measured result:** OCR mean character similarity 0.997 and word accuracy 0.967 across 3 pages; `pypdf` was 0 characters on every page.
- **Remaining failure:** the preventive-care page ground truth “Mammography screening starts at age 40…” was OCR’d as “age 4”. I reported the miss instead of hand-correcting it. At other render resolutions the engine produced “4o” or no text, so this is an engine limitation on this font/rendering, not a formatting bug I could tune away honestly.

## What I did not count as production failures

The 700-character-cap stress test is not a production wrong answer. Local extractive answers never reached the cap (0/40 over 700 chars; mean 172.9 chars, max 319 chars in the final run). The stress test joins top-5 chunks into a fake verbose answer; in that artificial candidate, 10/40 gold facts were present before `clean_answer(700)` and absent after. That measures truncation risk for a verbose provider, not observed live-LLM behavior. See `docs/evaluation/answer-cap.md`.

The historical live 30-case report (`docs/evaluation/live-30-case.md`) is also not used as a successes claim here: it ran with `webFallback=True`, so general answers were not reproducible. The reproducible local run is `docs/evaluation/local-30-case.md`: 28/30 passed with `WEB_FALLBACK=false`; the two failures are general-knowledge cases that need a live LLM by design.
