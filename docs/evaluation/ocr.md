# OCR extraction evaluation

- Run (UTC): 2026-12-07T16:15:07+00:00
- Mode: `offline-ocr` (no LLM, no network, no web fallback)
- Engine: `rapidocr-onnxruntime` + `pymupdf` at 150 DPI
- Input: generated image-only PDFs with no text layer
- Baseline: `pypdf` text extraction

| Page | pypdf chars | OCR chars | Char similarity | Word accuracy |
|---|---:|---:|---:|---:|
| prior-auth | 0 | 73 | 1.000 | 1.000 |
| preventive | 0 | 62 | 0.992 | 0.900 |
| appeals | 0 | 53 | 1.000 | 1.000 |

Mean character similarity: **0.997**

Mean word accuracy: **0.967**

`pypdf` returns 0 characters on every page, which is the silent-empty-text failure this fallback is designed to catch. Character similarity and word accuracy are computed after lowercasing and removing punctuation.

## Extracted text

### prior-auth

Ground truth: `Prior authorization for insulin pumps is reviewed within 5 business days.`

OCR:

```text
Prior authorization for insulin pumps is reviewed within 5 business days.
```

### preventive

Ground truth: `Mammography screening starts at age 40 and is covered annually.`

OCR:

```text
Mammography screening starts at age 4 and is covered annually.
```

### appeals

Ground truth: `The plan decides an expedited appeal within 72 hours.`

OCR:

```text
The plan decides an expedited appeal within 72 hours.
```

## Limitation

The preventive-care page is a genuine OCR miss: `40` was read as `4` at 150 DPI. That is why the mean word accuracy is 0.967 rather than 1.000. I did not hand-correct this output; the word-accuracy metric and the extracted text are both reported so the failure is visible. At other render resolutions the engine returned `4o` or failed entirely, so this is an engine limitation, not a formatting artifact. The optional OCR path is disabled from the default lightweight install; without `requirements-ocr.txt`, scanned PDFs now fail with an explicit install message instead of silently ingesting empty text.
