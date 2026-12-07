"""Run the labeled, offline retrieval and route-classification evaluation.

Examples:
    python scripts/eval_retrieval.py
    python scripts/eval_retrieval.py --method bm25 --chunk-words 120
    python scripts/eval_retrieval.py --report docs/evaluation/retrieval.md

This script does not call an LLM, the network, or the web. The retrieval
provider is recorded as ``offline-retrieval`` so these numbers cannot be
confused with a live-LLM answer-quality run.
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

from evaluation.core import (
    DEFAULT_CHUNK_WORDS,
    DEFAULT_GOLD_PATH,
    DEFAULT_OVERLAP_WORDS,
    build_retriever,
    chunk_documents,
    evaluate_retrieval,
    evaluate_routes,
    format_metrics_table,
    load_corpus,
    load_gold,
)
from app.intent import IntentClassifier

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def _report(
    *,
    method: str,
    chunk_words: int,
    overlap_words: int,
    retrieval: dict[str, object],
    routes: dict[str, object],
) -> str:
    n_rag = int(retrieval["n"])
    lines = [
        "# Retrieval and route-classification evaluation",
        "",
        f"- Run (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "- Mode: `offline-retrieval` (no LLM, no network, no web fallback)",
        f"- Corpus: {len(load_corpus())} synthetic healthcare policy documents",
        f"- Gold set: {int(routes['n'])} questions ({n_rag} RAG, {int(routes['n']) - n_rag} direct)",
        f"- Chunking: {chunk_words} words, {overlap_words} words overlap",
        f"- Retrieval: `{method}` — {retrieval['detail']}",
        "",
        "## Retrieval metrics",
        "",
        f"| Method | Recall@1 | Recall@3 | Recall@5 | MRR | nDCG@5 | Passage@5 |",
        "|---|---:|---:|---:|---:|---:|---:|",
        "| {method} | {r1:.3f} | {r3:.3f} | {r5:.3f} | {mrr:.3f} | {ndcg:.3f} | {passage:.3f} |".format(
            method=method,
            r1=float(retrieval["recall@1"]),
            r3=float(retrieval["recall@3"]),
            r5=float(retrieval["recall@5"]),
            mrr=float(retrieval["mrr"]),
            ndcg=float(retrieval["ndcg@5"]),
            passage=float(retrieval["passage@5"]),
        ),
        "",
        "Source-level relevance uses the first chunk from the correct source in the "
        "top 5. `Passage@5` additionally checks whether the labeled evidence phrase "
        "appears in a retrieved chunk (≥80% content-token overlap).",
        "",
        "## Route classification",
        "",
        "| Route | Precision | Recall | TP | FP | FN |",
        "|---|---:|---:|---:|---:|---:|",
        "| RAG_QUERY | {rp:.3f} | {rr:.3f} | {rtp} | {rfp} | {rfn} |".format(
            rp=float(routes["ragPrecision"]),
            rr=float(routes["ragRecall"]),
            rtp=routes["confusion"]["ragTp"],
            rfp=routes["confusion"]["ragFp"],
            rfn=routes["confusion"]["ragFn"],
        ),
        "| DIRECT_LLM | {dp:.3f} | {dr:.3f} | {dtp} | {dfp} | {dfn} |".format(
            dp=float(routes["directPrecision"]),
            dr=float(routes["directRecall"]),
            dtp=routes["confusion"]["directTp"],
            dfp=routes["confusion"]["directFp"],
            dfn=routes["confusion"]["directFn"],
        ),
        "",
        f"Accuracy: **{float(routes['accuracy']):.3f}** across {int(routes['n'])} questions.",
        "",
        "## Misses",
        "",
    ]
    misses = [row for row in retrieval["rows"] if row["rank"] is None]
    if not misses:
        lines.append("None at source level.")
    else:
        lines += [
            "| Question | Gold source | Top retrieved source |",
            "|---|---|---|",
        ]
        for row in misses:
            top = row["retrieved"][0]["sourceId"] if row["retrieved"] else "(none)"
            lines.append(f"| {row['query']} | {row['goldSource']} | {top} |")
    route_misses = [
        row for row in routes["rows"] if row["goldRoute"] != row["predictedRoute"]
    ]
    lines += ["", "## Route misses", ""]
    if not route_misses:
        lines.append("None.")
    else:
        lines += ["| Question | Gold | Predicted | Reason |", "|---|---|---|---|"]
        for row in route_misses:
            lines.append(
                f"| {row['query']} | {row['goldRoute']} | {row['predictedRoute']} | {row['reason']} |"
            )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", default=None)
    parser.add_argument("--gold", default=str(DEFAULT_GOLD_PATH))
    parser.add_argument("--chunk-words", type=int, default=DEFAULT_CHUNK_WORDS)
    parser.add_argument("--overlap-words", type=int, default=DEFAULT_OVERLAP_WORDS)
    parser.add_argument("--method", default="tfidf")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--report", default="reports/retrieval-eval.md")
    parser.add_argument("--json", default="reports/retrieval-eval.json")
    args = parser.parse_args()

    documents = load_corpus(args.corpus) if args.corpus else load_corpus()
    questions = load_gold(args.gold)
    chunks = chunk_documents(documents, args.chunk_words, args.overlap_words)
    retriever = build_retriever(args.method, chunks)
    retrieval = evaluate_retrieval(questions, retriever, top_k=args.top_k)
    routes = evaluate_routes(questions, chunks)

    print(format_metrics_table([retrieval]))
    print()
    print(
        "Route accuracy {:.3f}; RAG precision {:.3f}, recall {:.3f}; "
        "DIRECT precision {:.3f}, recall {:.3f}".format(
            float(routes["accuracy"]),
            float(routes["ragPrecision"]),
            float(routes["ragRecall"]),
            float(routes["directPrecision"]),
            float(routes["directRecall"]),
        )
    )
    print(f"Chunks: {len(chunks)}; questions: {len(questions)}")

    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        _report(
            method=args.method,
            chunk_words=args.chunk_words,
            overlap_words=args.overlap_words,
            retrieval=retrieval,
            routes=routes,
        ),
        encoding="utf-8",
    )
    json_path = Path(args.json)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(
            {
                "mode": "offline-retrieval",
                "llmProvider": None,
                "webFallback": False,
                "runAt": datetime.now(timezone.utc).isoformat(),
                "chunkWords": args.chunk_words,
                "overlapWords": args.overlap_words,
                "corpusDocuments": len(documents),
                "chunks": len(chunks),
                "retrieval": retrieval,
                "routes": routes,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
