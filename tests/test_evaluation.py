from __future__ import annotations

from evaluation.core import (
    Bm25Retriever,
    Chunk,
    build_retriever,
    chunk_documents,
    evaluate_retrieval,
    evaluate_routes,
    load_corpus,
    load_gold,
)


def test_gold_set_has_required_labels():
    questions = load_gold()
    assert 40 <= len(questions) <= 60
    assert sum(question.route == "RAG_QUERY" for question in questions) >= 35
    assert sum(question.route == "DIRECT_LLM" for question in questions) >= 5
    assert all(question.source and question.evidence for question in questions if question.route == "RAG_QUERY")


def test_baseline_retrieval_metrics_are_measured():
    documents = load_corpus()
    questions = load_gold()
    chunks = chunk_documents(documents, chunk_words=60, overlap_words=12)
    result = evaluate_retrieval(questions, build_retriever("tfidf", chunks))
    assert result["n"] == 40
    assert result["recall@5"] >= 0.90
    assert result["passage@5"] >= 0.90
    assert result["mrr"] >= 0.90


def test_bm25_retriever_ranks_exact_terms_first():
    chunks = [
        Chunk("a.md", 0, "insulin pump prior authorization"),
        Chunk("b.md", 0, "cardiac MRI prior authorization"),
    ]
    hits = Bm25Retriever(chunks).rank("insulin pump authorization", top_k=2)
    assert hits
    assert hits[0].chunk.source_id == "a.md"


def test_route_classification_metrics_are_measured():
    documents = load_corpus()
    questions = load_gold()
    chunks = chunk_documents(documents, chunk_words=60, overlap_words=12)
    result = evaluate_routes(questions, chunks)
    assert result["n"] == 50
    assert result["accuracy"] >= 0.90
    assert result["ragRecall"] >= 0.90
    assert result["directRecall"] >= 0.80
