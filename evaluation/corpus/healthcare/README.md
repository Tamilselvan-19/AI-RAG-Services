# Healthcare evaluation corpus

This is a **synthetic** healthcare payer-policy corpus written for retrieval evaluation. It is modeled on the structure and vocabulary of public payer policies and prior-authorization documents, but it is not a real payer policy, clinical guideline, or medical advice. The facts are invented so that every gold question has one unambiguous source passage.

The corpus is deliberately small (8 documents, roughly 300-400 words each) so the full evaluation can run offline and reproducibly. PDF/scan ingestion is evaluated separately with the OCR script; these source files are Markdown so that gold labels remain readable and diffable.
