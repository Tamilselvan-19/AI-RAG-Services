"""Compare retrieval backends on the same labeled gold set.

Methods: production TF-IDF, BM25, dense MiniLM embeddings, hybrid reciprocal
rank fusion (RRF), and hybrid plus a cross-encoder reranker. The corpus and
chunking are held fixed so the only variable is the retriever.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evaluation.core import (
    Bm25Retriever,
    CrossEncoderReranker,
    DenseRetriever,
    HybridRrfRetriever,
    TfidfRetriever,
    chunk_documents,
    evaluate_retrieval,
    load_corpus,
    load_gold,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def _misses(result: dict[str, object]) -> list[dict[str, object]]:
    return [
        row
        for row in result["rows"]  # type: ignore[attr-defined]
        if row["rank"] is None or row["rank"] != 1 or not row["passage@5"]
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", default="docs/evaluation/retrieval-methods.md")
    parser.add_argument("--json", default="reports/retrieval-methods.json")
    args = parser.parse_args()

    documents = load_corpus()
    questions = load_gold()
    chunks = chunk_documents(documents)

    tfidf = TfidfRetriever(chunks)
    bm25 = Bm25Retriever(chunks)
    builders: list[tuple[str, object]] = [
        ("tfidf", lambda: tfidf),
        ("bm25", lambda: bm25),
    ]

    dense = None
    dense_error: str | None = None
    try:
        dense = DenseRetriever(chunks)
    except Exception as exc:  # pragma: no cover - exercised only without eval extras
        dense_error = f"{type(exc).__name__}: {exc}"

    if dense is not None:
        hybrid = HybridRrfRetriever([tfidf, bm25, dense])
        builders += [
            ("dense", lambda: dense),
            ("hybrid", lambda: hybrid),
            ("hybrid_rerank", lambda: CrossEncoderReranker(hybrid)),
        ]
    else:
        builders += [
            ("dense", None),
            ("hybrid", None),
            ("hybrid_rerank", None),
        ]

    rows: list[dict[str, object]] = []
    results: dict[str, object] = {}
    for method, builder in builders:
        if builder is None:
            rows.append(
                {
                    "method": method,
                    "detail": "skipped: optional eval extras unavailable",
                    "error": dense_error,
                }
            )
            continue
        started = time.perf_counter()
        retriever = builder()  # type: ignore[operator]
        result = evaluate_retrieval(questions, retriever)
        elapsed = time.perf_counter() - started
        rows.append(result)
        results[method] = result
        print(
            "{method:<14} R@1={r1:.3f} R@3={r3:.3f} R@5={r5:.3f} MRR={mrr:.3f} "
            "nDCG={ndcg:.3f} passage={passage:.3f} ({elapsed:.1f}s)".format(
                method=method,
                r1=float(result["recall@1"]),
                r3=float(result["recall@3"]),
                r5=float(result["recall@5"]),
                mrr=float(result["mrr"]),
                ndcg=float(result["ndcg@5"]),
                passage=float(result["passage@5"]),
                elapsed=elapsed,
            )
        )

    completed = [row for row in rows if "recall@1" in row]
    best = max(
        completed,
        key=lambda row: (
            float(row["ndcg@5"]),
            float(row["mrr"]),
            float(row["recall@1"]),
        ),
    )
    production = results.get("tfidf", {})

    lines = [
        "# Retrieval-method comparison",
        "",
        f"- Run (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "- Mode: `offline-retrieval` (no LLM, no network, no web fallback)",
        "- Corpus: 8 synthetic healthcare policy documents",
        "- Gold set: 50 questions (40 RAG, 10 direct)",
        "- Chunking held fixed: 120 words, 12 words overlap",
        "- Dense model: `sentence-transformers/all-MiniLM-L6-v2` via fastembed (ONNX)",
        "- Reranker: `Xenova/ms-marco-MiniLM-L-6-v2` cross-encoder via fastembed",
        "",
        "| Method | Recall@1 | Recall@3 | Recall@5 | MRR | nDCG@5 | Passage@5 | Detail |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        if "recall@1" not in row:
            lines.append(
                "| {method} | skipped | skipped | skipped | skipped | skipped | skipped | {detail} |".format(
                    **row
                )
            )
        else:
            lines.append(
                "| {method} | {r1:.3f} | {r3:.3f} | {r5:.3f} | {mrr:.3f} | {ndcg:.3f} | {passage:.3f} | {detail} |".format(
                    method=row["method"],
                    r1=float(row["recall@1"]),
                    r3=float(row["recall@3"]),
                    r5=float(row["recall@5"]),
                    mrr=float(row["mrr"]),
                    ndcg=float(row["ndcg@5"]),
                    passage=float(row["passage@5"]),
                    detail=row["detail"],
                )
            )
    lines += [
        "",
        f"Best by nDCG@5/MRR/Recall@1: **{best['method']}** "
        f"(nDCG@5 {float(best['ndcg@5']):.3f}, MRR {float(best['mrr']):.3f}, "
        f"Recall@1 {float(best['recall@1']):.3f}).",
        "",
    ]
    if production:
        lines += [
            f"Production TF-IDF remains the default: Recall@1 {float(production['recall@1']):.3f}, "
            f"MRR {float(production['mrr']):.3f}, nDCG@5 {float(production['ndcg@5']):.3f}. "
            "The dense and reranker numbers are an experiment, not a runtime change; adding "
            "fastembed/ONNX models to the deployed service would change its size and cold-start "
            "behavior, so I did not adopt them for a gain that is not visible on this gold set.",
            "",
        ]

    lines += ["## Non-perfect questions by method", ""]
    any_misses = False
    for method, result in results.items():
        misses = _misses(result)
        if not misses:
            continue
        any_misses = True
        lines += [f"### {method}", "", "| Question | Gold | Rank | Passage@5 | Top sources |", "|---|---|---:|---:|---|"]
        for row in misses:
            top = ", ".join(hit["sourceId"] for hit in row["retrieved"][:3]) or "(none)"
            lines.append(
                "| {query} | {gold} | {rank} | {passage} | {top} |".format(
                    query=row["query"],
                    gold=row["goldSource"],
                    rank=row["rank"] if row["rank"] is not None else "-",
                    passage="yes" if row["passage@5"] else "no",
                    top=top,
                )
            )
        lines.append("")
    if not any_misses:
        lines += ["No method had a non-perfect question on this gold set.", ""]

    lines += [
        "## Reproduce",
        "",
        "```bash",
        "pip install -r requirements-eval.txt",
        "python scripts/eval_retrieval_methods.py",
        "```",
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
                "mode": "offline-retrieval",
                "llmProvider": None,
                "webFallback": False,
                "runAt": datetime.now(timezone.utc).isoformat(),
                "chunkWords": 120,
                "overlapWords": 12,
                "results": rows,
                "best": best,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
