from __future__ import annotations

import io

import pytest

from app.file_ingest import extract_text

pymupdf = pytest.importorskip("pymupdf")
PIL = pytest.importorskip("PIL")
pytest.importorskip("rapidocr_onnxruntime")

from PIL import Image, ImageDraw, ImageFont  # noqa: E402


def make_scanned_pdf(text: str) -> bytes:
    image = Image.new("RGB", (1800, 500), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=52)
    draw.text((70, 170), text, fill="black", font=font)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")

    document = pymupdf.open()
    page = document.new_page(width=900, height=250)
    page.insert_image(page.rect, stream=buffer.getvalue())
    pdf_bytes = document.tobytes()
    document.close()
    return pdf_bytes


def test_scanned_pdf_falls_back_to_ocr():
    pdf_bytes = make_scanned_pdf("Prior authorization is required for insulin pumps.")
    text = extract_text("scanned-policy.pdf", pdf_bytes)
    normalized = text.lower()
    assert "insulin" in normalized
    assert "pump" in normalized
    assert "prior authorization" in normalized


def test_image_upload_uses_ocr():
    image = Image.new("RGB", (1800, 500), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=52)
    draw.text((70, 170), "Mammography starts at age 40.", fill="black", font=font)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    text = extract_text("scanned-page.png", buffer.getvalue())
    assert "mammography" in text.lower()
    assert "40" in text
