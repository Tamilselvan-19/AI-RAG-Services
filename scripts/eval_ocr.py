"""Measure OCR extraction on generated image-only PDF pages.

The pages contain known healthcare policy sentences. `pypdf` cannot read them
because there is no text layer; the app should detect that and use OCR.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.file_ingest import extract_text, ocr_available

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PAGES = [
    ("prior-auth", "Prior authorization for insulin pumps is reviewed within 5 business days."),
    ("preventive", "Mammography screening starts at age 40 and is covered annually."),
    ("appeals", "The plan decides an expedited appeal within 72 hours."),
]


def _make_scanned_pdf(text: str) -> bytes:
    from PIL import Image, ImageDraw, ImageFont
    import pymupdf

    image = Image.new("RGB", (2200, 600), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=64)
    draw.text((80, 210), text, fill="black", font=font)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")

    document = pymupdf.open()
    page = document.new_page(width=1100, height=300)
    page.insert_image(page.rect, stream=buffer.getvalue())
    result = document.tobytes()
    document.close()
    return result


def _normalise(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def _word_accuracy(truth: str, actual: str) -> float:
    expected = _normalise(truth).split()
    observed = _normalise(actual).split()
    if not expected:
        return 1.0
    matcher = SequenceMatcher(None, expected, observed)
    matches = sum(block.size for block in matcher.get_matching_blocks())
    return matches / len(expected)


def _pypdf_text(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    return "\n".join((page.extract_text() or "").strip() for page in reader.pages).strip()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", default="reports/ocr-eval.md")
    parser.add_argument("--json", default="reports/ocr-eval.json")
    args = parser.parse_args()

    if not ocr_available():
        print("OCR extras are not installed; cannot run this evaluation.", file=sys.stderr)
        return 2

    rows = []
    for name, truth in PAGES:
        pdf_bytes = _make_scanned_pdf(truth)
        raw_text = _pypdf_text(pdf_bytes)
        extracted = extract_text(f"{name}.pdf", pdf_bytes)
        char_ratio = SequenceMatcher(
            None, _normalise(truth), _normalise(extracted)
        ).ratio()
        rows.append(
            {
                "page": name,
                "groundTruth": truth,
                "pypdfChars": len(raw_text),
                "ocrText": extracted,
                "charSimilarity": char_ratio,
                "wordAccuracy": _word_accuracy(truth, extracted),
            }
        )

    average_chars = sum(row["charSimilarity"] for row in rows) / len(rows)
    average_words = sum(row["wordAccuracy"] for row in rows) / len(rows)
    lines = [
        "# OCR extraction evaluation",
        "",
        f"- Run (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "- Mode: `offline-ocr` (no LLM, no network, no web fallback)",
        "- Engine: `rapidocr-onnxruntime` + `pymupdf` at 150 DPI",
        "- Input: generated image-only PDFs with no text layer",
        "- Baseline: `pypdf` text extraction",
        "",
        "| Page | pypdf chars | OCR chars | Char similarity | Word accuracy |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            "| {page} | {pypdf} | {ocr} | {char:.3f} | {word:.3f} |".format(
                page=row["page"],
                pypdf=row["pypdfChars"],
                ocr=len(row["ocrText"]),
                char=row["charSimilarity"],
                word=row["wordAccuracy"],
            )
        )
    lines += [
        "",
        f"Mean character similarity: **{average_chars:.3f}**",
        "",
        f"Mean word accuracy: **{average_words:.3f}**",
        "",
        "`pypdf` returns 0 characters on every page, which is the silent-empty-text "
        "failure this fallback is designed to catch. Character similarity and word "
        "accuracy are computed after lowercasing and removing punctuation.",
        "",
        "## Extracted text",
        "",
    ]
    for row in rows:
        lines += [f"### {row['page']}", "", f"Ground truth: `{row['groundTruth']}`", "", "OCR:", "", "```text", row["ocrText"], "```", ""]

    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    json_path = Path(args.json)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(
            {
                "mode": "offline-ocr",
                "llmProvider": None,
                "webFallback": False,
                "runAt": datetime.now(timezone.utc).isoformat(),
                "engine": "rapidocr-onnxruntime + pymupdf",
                "rows": rows,
                "meanCharSimilarity": average_chars,
                "meanWordAccuracy": average_words,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("\n".join(lines[:18]))
    print(f"\nReport: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
