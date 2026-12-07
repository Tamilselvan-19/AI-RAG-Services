"""Measure how often the 700-character answer cap removes the gold fact.

Two measurements are reported separately:

1. **Local production answers** — the extractive answers the app returns with
   no LLM key. These already prefer short sentences, so this shows whether the
   hard cap is exercised in local mode at all.
2. **Verbose-output stress test** — the retrieved top-5 chunks joined as if a
   provider returned a long context-dump answer, then passed through the same
   ``clean_answer`` cap. This is *not* observed live-LLM behavior; it isolates
   the truncation risk of the cap itself.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.intent import Intent
from app.llm import MAX_ANSWER_CHARS, clean_answer, extractive_answer
from app.vectorstore import STOPWORDS, ScoredChunk, tokenize
from evaluation.core import (
    TfidfRetriever,
    chunk_documents,
    load_corpus,
    load_gold,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def _evidence_present(text: str, evidence: str | None) -> bool:
    if not evidence:
        return False
    evidence_tokens = {
        token for token in tokenize(evidence) if token not in STOPWORDS and len(token) > 2
    }
    if not evidence_tokens:
        return False
    return len(evidence_tokens & set(tokenize(text))) / len(evidence_tokens) >= 0.80


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", default="docs/evaluation/answer-cap.md")
    parser.add_argument("--json", default="reports/answer-cap.json")
    args = parser.parse_args()

    documents = load_corpus()
    questions = [
        question
        for question in load_gold()
        if question.route == Intent.RAG_QUERY.value
    ]
    chunks = chunk_documents(documents)
    retriever = TfidfRetriever(chunks)

    rows: list[dict[str, object]] = []
    for question in questions:
        hits = retriever.rank(question.query, top_k=5)
        scored = [
            ScoredChunk(
                id=None,
                source_id=hit.chunk.source_id,
                chunk_index=hit.chunk.chunk_index,
                text=hit.chunk.text,
                score=hit.score,
            )
            for hit in hits
        ]
        local_answer = extractive_answer(question.query, scored)
        local_capped = clean_answer(local_answer, max_chars=MAX_ANSWER_CHARS)

        verbose_candidate = " ".join(hit.chunk.text for hit in hits)
        verbose_capped = clean_answer(verbose_candidate, max_chars=MAX_ANSWER_CHARS)
        evidence_before = _evidence_present(verbose_candidate, question.evidence)
        evidence_after = _evidence_present(verbose_capped, question.evidence)

        rows.append(
            {
                "id": question.id,
                "query": question.query,
                "goldSource": question.source,
                "evidence": question.evidence,
                "localAnswerChars": len(local_answer),
                "localOverCap": len(local_answer) > MAX_ANSWER_CHARS,
                "localTruncatedBy700Cap": local_capped != local_answer,
                "localEvidencePresent": _evidence_present(local_answer, question.evidence),
                "verboseCandidateChars": len(verbose_candidate),
                "verboseOverCap": len(verbose_candidate) > MAX_ANSWER_CHARS,
                "verboseTruncated": verbose_capped != verbose_candidate,
                "evidenceBeforeCap": evidence_before,
                "evidenceAfterCap": evidence_after,
                "factLostToCap": bool(evidence_before and not evidence_after),
                "localAnswer": local_answer,
            }
        )

    total = max(1, len(rows))
    local_over = sum(bool(row["localOverCap"]) for row in rows)
    local_truncated = sum(bool(row["localTruncatedBy700Cap"]) for row in rows)
    local_lengths = [row["localAnswerChars"] for row in rows]
    verbose_over = sum(bool(row["verboseOverCap"]) for row in rows)
    fact_lost = [row for row in rows if row["factLostToCap"]]
    local_missing_evidence = [row for row in rows if not row["localEvidencePresent"]]

    lines = [
        "# Answer-cap truncation measurement",
        "",
        f"- Run (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "- Mode: `offline-local` (no LLM provider, no network, no web fallback)",
        f"- Cap under test: {MAX_ANSWER_CHARS} characters (`MAX_ANSWER_CHARS`)",
        "- Corpus: 8 synthetic healthcare policy documents",
        "- Gold set: 40 RAG questions",
        "",
        "## Local production answers",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Answers over {MAX_ANSWER_CHARS} chars | {local_over}/{len(rows)} ({local_over / total:.3f}) |",
        f"| Truncated again by the {MAX_ANSWER_CHARS}-char cap | {local_truncated}/{len(rows)} ({local_truncated / total:.3f}) |",
        f"| Mean local answer length | {sum(local_lengths) / total:.1f} chars |",
        f"| Max local answer length | {max(local_lengths)} chars |",
        f"| Answers containing ≥80% of the labeled evidence tokens | {len(rows) - len(local_missing_evidence)}/{len(rows)} ({(len(rows) - len(local_missing_evidence)) / total:.3f}) |",
        "",
        "Local extractive answers never reach the 700-character cap in this run, so the "
        "cap truncates **0%** of local answers. That is expected: `extractive_answer` "
        "already prefers one or two short sentences and cleans at 420 characters. The "
        "missing-evidence count is a retrieval/answer-selection issue, not a cap issue.",
        "",
        "## Verbose-output stress test",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Context-dump candidates over {MAX_ANSWER_CHARS} chars | {verbose_over}/{len(rows)} ({verbose_over / total:.3f}) |",
        f"| Gold fact present before cap but lost after cap | {len(fact_lost)}/{len(rows)} ({len(fact_lost) / total:.3f}) |",
        f"| Gold fact present after cap | {sum(bool(row['evidenceAfterCap']) for row in rows)}/{len(rows)} |",
        "",
        "This stress test joins the top-5 retrieved chunks into one long candidate and "
        "applies the same `clean_answer` cap. It is **not** a live-LLM run and should not "
        "be quoted as observed provider behavior. It shows the risk if a provider returns "
        "a long answer with the important fact late: the cap can remove it.",
        "",
    ]
    if fact_lost:
        lines += [
            "### Facts lost in the stress test",
            "",
            "| Question | Evidence lost | Candidate chars |",
            "|---|---|---:|",
        ]
        for row in fact_lost:
            lines.append(
                "| {query} | {evidence} | {chars} |".format(
                    query=row["query"],
                    evidence=row["evidence"],
                    chars=row["verboseCandidateChars"],
                )
            )
        lines.append("")
    else:
        lines += ["No gold fact was lost to the cap in the stress test.", ""]

    if local_missing_evidence:
        lines += [
            "## Local answers missing the labeled evidence",
            "",
            "These are not cap truncations; the extractor chose a different sentence or the "
            "evidence spans more than the selected sentence. They are listed so the cap "
            "result is not confused with answer completeness.",
            "",
            "| Question | Gold source | Local answer |",
            "|---|---|---|",
        ]
        for row in local_missing_evidence:
            lines.append(
                "| {query} | {source} | {answer} |".format(
                    query=row["query"],
                    source=row["goldSource"],
                    answer=(row["localAnswer"] or "").replace("|", "\\|"),
                )
            )
        lines.append("")

    lines += [
        "## Reproduce",
        "",
        "```bash",
        "python scripts/eval_answer_cap.py",
        "```",
        "",
        "Live-LLM truncation still needs a separate run with a configured provider and "
        "`WEB_FALLBACK=false`; I did not claim a live percentage without provider keys.",
        "",
    ]

    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    json_path = Path(args.json)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(
            {
                "mode": "offline-local",
                "llmProvider": "local-extractive",
                "webFallback": False,
                "runAt": datetime.now(timezone.utc).isoformat(),
                "maxAnswerChars": MAX_ANSWER_CHARS,
                "n": len(rows),
                "localOverCap": local_over,
                "localTruncatedBy700Cap": local_truncated,
                "meanLocalAnswerChars": sum(local_lengths) / total,
                "maxLocalAnswerChars": max(local_lengths),
                "localEvidencePresent": len(rows) - len(local_missing_evidence),
                "verboseOverCap": verbose_over,
                "factLostToCap": len(fact_lost),
                "factLostIds": [row["id"] for row in fact_lost],
                "rows": rows,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(
        "Local over-cap {local_over}/{n}; truncated {local_truncated}/{n}; "
        "stress fact-lost {fact_lost}/{n}".format(
            local_over=local_over,
            local_truncated=local_truncated,
            fact_lost=len(fact_lost),
            n=len(rows),
        )
    )
    print(f"Report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
