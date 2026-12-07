from __future__ import annotations

import io
import zipfile
from pathlib import Path
from xml.etree import ElementTree

SUPPORTED_EXTENSIONS = {
    ".txt", ".md", ".markdown", ".csv", ".json", ".log", ".pdf", ".docx",
    ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp",
}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
MIN_PDF_TEXT_CHARS = 24


class FileIngestError(ValueError):
    """Raised when an uploaded file type or content cannot be ingested."""


def _safe_filename(value: str) -> str:
    # Treat both separators as path separators so Windows-style traversal names
    # are sanitized when the app runs on Linux (Render).
    normalized = (value or "").replace("\\", "/")
    return Path(normalized).name


def is_supported(filename: str) -> bool:
    return Path((filename or "").replace("\\", "/")).suffix.lower() in SUPPORTED_EXTENSIONS


def normalize_source_id(filename: str, provided: str | None) -> str:
    candidate = (provided or "").strip()
    if candidate:
        return _safe_filename(candidate) or "uploaded-document"
    return _safe_filename(filename) or "uploaded-document"


def _localname(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _extract_docx_text(data: bytes) -> str:
    # Primary path: the open-source python-docx library.
    try:
        from docx import Document

        document = Document(io.BytesIO(data))
        parts: list[str] = []
        for paragraph in document.paragraphs:
            if paragraph.text.strip():
                parts.append(paragraph.text.strip())
        for table in document.tables:
            for row in table.rows:
                cells = [" ".join(cell.text.split()) for cell in row.cells if cell.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
        return "\n".join(parts)
    except ImportError:
        pass
    except Exception as exc:
        raise FileIngestError("Could not read DOCX file") from exc

    # Fallback path: read word/document.xml directly from the DOCX zip package.
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            xml_bytes = archive.read("word/document.xml")
    except Exception as exc:
        raise FileIngestError("Could not read DOCX file") from exc

    try:
        root = ElementTree.fromstring(xml_bytes)
    except Exception as exc:
        raise FileIngestError("Could not parse DOCX document") from exc

    paragraphs: list[str] = []
    for paragraph in root.iter():
        if _localname(paragraph.tag) != "p":
            continue
        texts = [
            element.text
            for element in paragraph.iter()
            if _localname(element.tag) == "t" and element.text
        ]
        if texts:
            paragraphs.append("".join(texts))
    return "\n".join(paragraphs)


def _extract_pdf_text_pypdf(data: bytes) -> str:
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        parts: list[str] = []
        for page in reader.pages:
            text = page.extract_text() or ""
            if text.strip():
                parts.append(text.strip())
        return "\n\n".join(parts)
    except Exception as exc:
        raise FileIngestError("Could not read PDF file") from exc


def _ocr_engine():
    """Load the OCR engine lazily so normal text files stay lightweight."""

    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError as exc:
        raise FileIngestError(
            "This file appears to be a scanned image and OCR support is not installed. "
            "Install the optional OCR dependencies with: pip install -r requirements-ocr.txt"
        ) from exc
    return RapidOCR()


def _ocr_image_bytes(data: bytes) -> str:
    engine = _ocr_engine()
    try:
        result, _elapsed = engine(data)
    except Exception as exc:
        raise FileIngestError("OCR could not read the image") from exc
    lines: list[str] = []
    for item in result or []:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            text = str(item[1]).strip()
            if text:
                lines.append(text)
    return "\n".join(lines)


def _ocr_pdf_text(data: bytes) -> str:
    try:
        import pymupdf
    except ImportError as exc:
        raise FileIngestError(
            "This PDF contains no selectable text. Install the optional OCR dependencies "
            "with: pip install -r requirements-ocr.txt"
        ) from exc

    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise FileIngestError("Could not open PDF for OCR") from exc

    engine = _ocr_engine()
    pages: list[str] = []
    try:
        for page in document:
            pixmap = page.get_pixmap(dpi=150, alpha=False)
            image_bytes = pixmap.tobytes("png")
            result, _elapsed = engine(image_bytes)
            lines = []
            for item in result or []:
                if isinstance(item, (list, tuple)) and len(item) >= 2:
                    text = str(item[1]).strip()
                    if text:
                        lines.append(text)
            if lines:
                pages.append("\n".join(lines))
    except FileIngestError:
        raise
    except Exception as exc:
        raise FileIngestError("OCR could not read the scanned PDF") from exc
    finally:
        document.close()
    return "\n\n".join(pages)


def _extract_pdf_text(data: bytes) -> str:
    text = _extract_pdf_text_pypdf(data)
    if len(text.strip()) >= MIN_PDF_TEXT_CHARS:
        return text

    # pypdf silently returns an empty string for image-only PDFs. Fall back to
    # OCR instead of accepting an empty document, and surface a clear error if
    # the optional OCR extras are not installed.
    ocr_text = _ocr_pdf_text(data)
    if ocr_text.strip():
        return ocr_text
    if text.strip():
        return text
    raise FileIngestError("No readable text found in PDF, including OCR")


def ocr_available() -> bool:
    try:
        import pymupdf  # noqa: F401
        import rapidocr_onnxruntime  # noqa: F401
    except ImportError:
        return False
    return True


def extract_text(filename: str, data: bytes) -> str:
    extension = Path(filename or "").suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise FileIngestError(f"Unsupported file type '{extension or 'unknown'}'. Supported: {supported}")
    if extension == ".pdf":
        return _extract_pdf_text(data)
    if extension == ".docx":
        return _extract_docx_text(data)
    if extension in IMAGE_EXTENSIONS:
        return _ocr_image_bytes(data)
    return data.decode("utf-8-sig", errors="replace")
