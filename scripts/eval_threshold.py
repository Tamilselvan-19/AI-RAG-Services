"""Sweep the intent classifier's cosine floor and content-coverage floor.

The route gold labels are 40 healthcare RAG questions and 10 general questions.
The positive class for the precision/recall plot is RAG_QUERY.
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

from app.intent import IntentClassifier
from evaluation.core import (
    chunk_documents,
    evaluate_routes,
    load_corpus,
    load_gold,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

COSINE_FLOORS = (0.00, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50)
COVERAGE_FLOORS = (0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90)


def f1(precision: float, recall: float) -> float:
    return 2 * precision * recall / max(1e-12, precision + recall)


def svg_plot(points: list[dict[str, float]], current: dict[str, float], path: Path) -> None:
    width, height = 720, 480
    left, right, top, bottom = 76, 24, 32, 64
    plot_width = width - left - right
    plot_height = height - top - bottom

    def x(value: float) -> float:
        return left + value * plot_width

    def y(value: float) -> float:
        return top + (1.0 - value) * plot_height

    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_height}" stroke="#334155" stroke-width="1"/>',
        f'<line x1="{left}" y1="{top + plot_height}" x2="{left + plot_width}" y2="{top + plot_height}" stroke="#334155" stroke-width="1"/>',
    ]
    for tick in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
        elements.append(
            f'<line x1="{x(tick):.1f}" y1="{top}" x2="{x(tick):.1f}" y2="{top + plot_height}" stroke="#e2e8f0" stroke-width="1"/>'
        )
        elements.append(
            f'<line x1="{left}" y1="{y(tick):.1f}" x2="{left + plot_width}" y2="{y(tick):.1f}" stroke="#e2e8f0" stroke-width="1"/>'
        )
        elements.append(
            f'<text x="{x(tick):.1f}" y="{top + plot_height + 22}" font-family="sans-serif" font-size="12" text-anchor="middle">{tick:.1f}</text>'
        )
        elements.append(
            f'<text x="{left - 10}" y="{y(tick + 0.0):.1f}" font-family="sans-serif" font-size="12" text-anchor="end">{tick:.1f}</text>'
        )
    elements += [
        f'<text x="{left + plot_width / 2}" y="{height - 16}" font-family="sans-serif" font-size="14" text-anchor="middle">RAG recall</text>',
        f'<text x="18" y="{top + plot_height / 2}" font-family="sans-serif" font-size="14" text-anchor="middle" transform="rotate(-90 18 {top + plot_height / 2})">RAG precision</text>',
    ]
    for point in points:
        px, py = x(point["ragRecall"]), y(point["ragPrecision"])
        elements.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.2" fill="#2563eb" fill-opacity="0.65"/>'
        )
    cx, cy = x(current["ragRecall"]), y(current["ragPrecision"])
    elements += [
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="7" fill="none" stroke="#dc2626" stroke-width="2"/>',
        f'<text x="{cx + 10:.1f}" y="{cy - 9:.1f}" font-family="sans-serif" font-size="13" fill="#dc2626">current 0.20 / 0.50</text>',
        "</svg>",
    ]
    path.write_text("\n".join(elements), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", default="docs/evaluation/threshold-sweep.md")
    parser.add_argument("--plot", default="docs/evaluation/threshold-sweep.svg")
    parser.add_argument("--json", default="reports/threshold-sweep.json")
    args = parser.parse_args()

    documents = load_corpus()
    questions = load_gold()
    chunks = chunk_documents(documents)
    grid = []
    for coverage in COVERAGE_FLOORS:
        for floor in COSINE_FLOORS:
            result = evaluate_routes(
                questions,
                chunks,
                rag_floor=floor,
                coverage_floor=coverage,
            )
            grid.append(
                {
                    "cosineFloor": floor,
                    "coverageFloor": coverage,
                    "ragPrecision": result["ragPrecision"],
                    "ragRecall": result["ragRecall"],
                    "f1": f1(result["ragPrecision"], result["ragRecall"]),
                    "accuracy": result["accuracy"],
                }
            )

    current = next(
        row
        for row in grid
        if abs(row["cosineFloor"] - IntentClassifier.rag_floor) < 1e-12
        and abs(row["coverageFloor"] - 0.50) < 1e-12
    )
    best = max(grid, key=lambda row: (row["f1"], row["accuracy"], row["ragRecall"]))
    fixed_coverage = [row for row in grid if row["coverageFloor"] == 0.50]
    top = sorted(grid, key=lambda row: (row["f1"], row["accuracy"]), reverse=True)[:10]

    lines = [
        "# Intent threshold sweep",
        "",
        f"- Run (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "- Mode: `offline-retrieval` (no LLM, no network, no web fallback)",
        "- Corpus: 8 synthetic healthcare policy documents",
        "- Chunking: production 120 words, 12 overlap",
        "- Gold set: 50 questions (40 RAG_QUERY, 10 DIRECT_LLM)",
        "- Positive class for precision/recall: RAG_QUERY",
        "- Plot: `docs/evaluation/threshold-sweep.svg`",
        "",
        "`IntentClassifier` routes to RAG if the best lexical cosine is at least the "
        "cosine floor, or if content-word coverage is at least the coverage floor and "
        "the cosine is at least 0.05. The second rule is why lowering the cosine floor "
        "alone does not cover every case.",
        "",
        "## Current setting: cosine 0.20, coverage 0.50",
        "",
        "| RAG precision | RAG recall | F1 | Accuracy |",
        "|---:|---:|---:|---:|",
        "| {ragPrecision:.3f} | {ragRecall:.3f} | {f1:.3f} | {accuracy:.3f} |".format(**current),
        "",
        "## Cosine sweep at coverage 0.50",
        "",
        "| Cosine floor | RAG precision | RAG recall | F1 | Accuracy |",
        "|---:|---:|---:|---:|---:|",
    ]
    for row in fixed_coverage:
        lines.append(
            "| {cosineFloor:.2f} | {ragPrecision:.3f} | {ragRecall:.3f} | {f1:.3f} | {accuracy:.3f} |".format(
                **row
            )
        )
    lines += [
        "",
        "## Best 10 grid points",
        "",
        "| Cosine floor | Coverage floor | RAG precision | RAG recall | F1 | Accuracy |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for row in top:
        lines.append(
            "| {cosineFloor:.2f} | {coverageFloor:.2f} | {ragPrecision:.3f} | {ragRecall:.3f} | {f1:.3f} | {accuracy:.3f} |".format(
                **row
            )
        )
    lines += [
        "",
        f"Best RAG F1: **{best['f1']:.3f}** at cosine {best['cosineFloor']:.2f}, "
        f"coverage {best['coverageFloor']:.2f} (precision {best['ragPrecision']:.3f}, "
        f"recall {best['ragRecall']:.3f}, accuracy {best['accuracy']:.3f}).",
        "",
        "I kept the 0.20/0.50 defaults. The gold set is deliberately small and has only "
        "10 DIRECT_LLM examples, so a grid search that maximizes F1 on these 50 questions "
        "would overfit the labels. The sweep is evidence for the default being in a "
        "reasonable region, not a reason to tune on the eval set. The one observed route "
        "error and its effect are documented in `docs/failure-analysis.md`.",
        "",
        "## Reproduce",
        "",
        "```bash",
        "python scripts/eval_threshold.py",
        "```",
        "",
    ]
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    plot_path = Path(args.plot)
    plot_path.parent.mkdir(parents=True, exist_ok=True)
    svg_plot(grid, current, plot_path)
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
                "grid": grid,
                "current": current,
                "best": best,
                "top10": top,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Current: {current}")
    print(f"Best: {best}")
    print(f"Report: {report_path}")
    print(f"Plot: {plot_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
