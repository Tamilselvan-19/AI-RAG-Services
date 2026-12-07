"""Compare chunk sizes and overlap on the same gold set.

One row = one config, so the experiment is reproducible and does not depend on
the order in which documents were ingested.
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
    build_retriever,
    chunk_documents,
    evaluate_retrieval,
    evaluate_routes,
    load_corpus,
    load_gold,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CONFIGS = [(size, overlap) for size in (30, 60, 120, 200) for overlap in (0, 12)]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", default="docs/evaluation/chunking.md")
    parser.add_argument("--json", default="reports/chunking.json")
    args = parser.parse_args()

    documents = load_corpus()
    questions = load_gold()
    rows = []
    for size, overlap in CONFIGS:
        chunks = chunk_documents(documents, chunk_words=size, overlap_words=overlap)
        retrieval = evaluate_retrieval(questions, build_retriever("tfidf", chunks))
        routes = evaluate_routes(questions, chunks)
        row = {
            "chunkWords": size,
            "overlapWords": overlap,
            "chunks": len(chunks),
            "recall@1": retrieval["recall@1"],
            "recall@3": retrieval["recall@3"],
            "recall@5": retrieval["recall@5"],
            "mrr": retrieval["mrr"],
            "ndcg@5": retrieval["ndcg@5"],
            "passage@5": retrieval["passage@5"],
            "routeAccuracy": routes["accuracy"],
            "ragPrecision": routes["ragPrecision"],
            "ragRecall": routes["ragRecall"],
        }
        rows.append(row)
        print(
            "{chunkWords:>3}/{overlapWords:<2} chunks={chunks:>3} "
            "R@1={recall@1:.3f} R@3={recall@3:.3f} R@5={recall@5:.3f} "
            "MRR={mrr:.3f} nDCG={ndcg@5:.3f} passage={passage@5:.3f} "
            "route={routeAccuracy:.3f}".format(**row)
        )

    best = max(rows, key=lambda row: (row["ndcg@5"], row["mrr"], row["recall@1"]))
    lines = [
        "# Chunk-size and overlap experiment",
        "",
        f"- Run (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "- Mode: `offline-retrieval` (no LLM, no network, no web fallback)",
        "- Corpus: 8 synthetic healthcare policy documents",
        "- Gold set: 50 questions (40 RAG, 10 direct)",
        "- Retrieval held fixed: production TF-IDF + coverage boost",
        "- Overlap: 0 words (without) or 12 words (with)",
        "",
        "| Chunk words | Overlap | Chunks | Recall@1 | Recall@3 | Recall@5 | MRR | nDCG@5 | Passage@5 | Route acc. |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            "| {chunkWords} | {overlapWords} | {chunks} | {recall@1:.3f} | {recall@3:.3f} | {recall@5:.3f} | {mrr:.3f} | {ndcg@5:.3f} | {passage@5:.3f} | {routeAccuracy:.3f} |".format(
                **row
            )
        )
    lines += [
        "",
        f"Best by nDCG@5/MRR/Recall@1: **{best['chunkWords']} words, {best['overlapWords']} overlap** "
        f"(nDCG@5 {best['ndcg@5']:.3f}, MRR {best['mrr']:.3f}, Recall@1 {best['recall@1']:.3f}).",
        "",
        "The default 60/12 config is shown in the second row. The gold set is small and "
        "synthetic, so these differences are directional rather than statistical claims. "
        "The important check is that the chosen default is not obviously worse than the "
        "alternatives on the same labels.",
        "",
        "## Reproduce",
        "",
        "```bash",
        "python scripts/eval_chunking.py",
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
                "configs": CONFIGS,
                "rows": rows,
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
