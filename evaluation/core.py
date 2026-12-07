"""Offline retrieval evaluation for the RAG service.

The evaluation uses the production chunker and the production TF-IDF scorer
where possible. It never calls a live LLM, so every number is reproducible
without provider keys or web access.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from app.intent import Intent, IntentClassifier
from app.vectorstore import (
    STOPWORDS,
    RankedText,
    ScoredChunk,
    VectorStore,
    rank_tfidf_texts,
    tokenize,
)

EVALUATION_DIR = Path(__file__).resolve().parent
DEFAULT_CORPUS_DIR = EVALUATION_DIR / "corpus" / "healthcare"
DEFAULT_GOLD_PATH = EVALUATION_DIR / "gold" / "healthcare_questions.jsonl"
DEFAULT_CHUNK_WORDS = 120
DEFAULT_OVERLAP_WORDS = 12
DEFAULT_TOP_K = 5


@dataclass(frozen=True)
class CorpusDocument:
    source_id: str
    text: str


@dataclass(frozen=True)
class GoldQuestion:
    id: str
    query: str
    route: str
    source: str | None
    evidence: str | None
    notes: str = ""


@dataclass(frozen=True)
class Chunk:
    source_id: str
    chunk_index: int
    text: str


@dataclass(frozen=True)
class RetrievalHit:
    chunk: Chunk
    score: float


def load_corpus(corpus_dir: Path | str = DEFAULT_CORPUS_DIR) -> list[CorpusDocument]:
    directory = Path(corpus_dir)
    documents: list[CorpusDocument] = []
    for path in sorted(directory.glob("*.md")):
        if path.name.lower() == "readme.md":
            continue
        text = path.read_text(encoding="utf-8").strip()
        if text:
            documents.append(CorpusDocument(source_id=path.name, text=text))
    if not documents:
        raise FileNotFoundError(f"No Markdown documents found in {directory}")
    return documents


def load_gold(path: Path | str = DEFAULT_GOLD_PATH) -> list[GoldQuestion]:
    questions: list[GoldQuestion] = []
    with Path(path).open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            payload = json.loads(line)
            route = str(payload.get("route") or "").strip().upper()
            if route not in {Intent.RAG_QUERY.value, Intent.DIRECT_LLM.value}:
                raise ValueError(f"Invalid route on line {line_number}: {route!r}")
            source = payload.get("source")
            evidence = payload.get("evidence")
            if route == Intent.RAG_QUERY.value and (not source or not evidence):
                raise ValueError(f"RAG question on line {line_number} needs source and evidence")
            questions.append(
                GoldQuestion(
                    id=str(payload["id"]),
                    query=str(payload["query"]),
                    route=route,
                    source=str(source) if source else None,
                    evidence=str(evidence) if evidence else None,
                    notes=str(payload.get("notes") or ""),
                )
            )
    if not 40 <= len(questions) <= 60:
        raise ValueError(f"Gold set must contain 40-60 questions, found {len(questions)}")
    return questions


def chunk_documents(
    documents: Sequence[CorpusDocument],
    chunk_words: int = DEFAULT_CHUNK_WORDS,
    overlap_words: int = DEFAULT_OVERLAP_WORDS,
) -> list[Chunk]:
    """Chunk the corpus with the exact production chunker."""

    chunker = VectorStore(":memory:", chunk_words=chunk_words, overlap_words=overlap_words)
    chunks: list[Chunk] = []
    for document in documents:
        for index, text in enumerate(chunker.chunk_text(document.text)):
            chunks.append(Chunk(document.source_id, index, text))
    return chunks


class Retriever:
    name = "base"
    detail = ""

    def rank(self, query: str, top_k: int = DEFAULT_TOP_K) -> list[RetrievalHit]:
        raise NotImplementedError


class TfidfRetriever(Retriever):
    name = "tfidf"
    detail = "production TF-IDF + content-word coverage boost"

    def __init__(self, chunks: Sequence[Chunk]):
        self.chunks = list(chunks)

    def rank(self, query: str, top_k: int = DEFAULT_TOP_K) -> list[RetrievalHit]:
        ranked: list[RankedText] = rank_tfidf_texts(
            query,
            [chunk.text for chunk in self.chunks],
            top_k=top_k,
            threshold=0.0,
        )
        return [
            RetrievalHit(chunk=self.chunks[item.index], score=float(item.score))
            for item in ranked
        ]


class Bm25Retriever(Retriever):
    name = "bm25"
    detail = "Okapi BM25 (k1=1.5, b=0.75)"

    def __init__(self, chunks: Sequence[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks = list(chunks)
        self.k1 = k1
        self.b = b
        self.tokens = [tokenize(chunk.text) for chunk in self.chunks]
        self.avg_length = (
            sum(len(tokens) for tokens in self.tokens) / max(1, len(self.tokens))
        )
        document_frequency: Counter[str] = Counter()
        for tokens in self.tokens:
            document_frequency.update(set(tokens))
        total = max(1, len(self.tokens))
        self.idf = {
            term: math.log(1.0 + (total - frequency + 0.5) / (frequency + 0.5))
            for term, frequency in document_frequency.items()
        }

    def rank(self, query: str, top_k: int = DEFAULT_TOP_K) -> list[RetrievalHit]:
        query_terms = tokenize(query)
        if not query_terms or not self.chunks:
            return []
        scores: list[RetrievalHit] = []
        for chunk, tokens in zip(self.chunks, self.tokens):
            frequencies = Counter(tokens)
            length = max(1, len(tokens))
            score = 0.0
            for term in query_terms:
                frequency = frequencies.get(term, 0)
                if not frequency:
                    continue
                denominator = frequency + self.k1 * (
                    1.0 - self.b + self.b * length / max(1e-9, self.avg_length)
                )
                score += self.idf.get(term, 0.0) * (
                    frequency * (self.k1 + 1.0) / denominator
                )
            if score > 0:
                scores.append(RetrievalHit(chunk=chunk, score=float(score)))
        scores.sort(key=lambda hit: hit.score, reverse=True)
        return scores[: max(1, top_k)]


def _normalise(vector: Iterable[float]) -> list[float]:
    values = [float(value) for value in vector]
    norm = math.sqrt(sum(value * value for value in values))
    if norm == 0:
        return values
    return [value / norm for value in values]


def _dot(left: Sequence[float], right: Sequence[float]) -> float:
    return sum(a * b for a, b in zip(left, right))


class DenseRetriever(Retriever):
    name = "dense"
    detail = "fastembed ONNX sentence-transformers/all-MiniLM-L6-v2 (384d cosine)"

    def __init__(self, chunks: Sequence[Chunk], model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self.chunks = list(chunks)
        self.model_name = model_name
        try:
            from fastembed import TextEmbedding
        except ImportError as exc:
            raise RuntimeError(
                "Dense retrieval requires the optional eval extras: "
                "pip install -r requirements-eval.txt"
            ) from exc
        self._model = TextEmbedding(model_name)
        self._vectors = [
            _normalise(vector)
            for vector in self._model.embed([chunk.text for chunk in self.chunks])
        ]

    def rank(self, query: str, top_k: int = DEFAULT_TOP_K) -> list[RetrievalHit]:
        if not self.chunks:
            return []
        query_vector = _normalise(next(iter(self._model.embed([query]))))
        scores = [
            RetrievalHit(chunk=chunk, score=float(_dot(query_vector, vector)))
            for chunk, vector in zip(self.chunks, self._vectors)
        ]
        scores.sort(key=lambda hit: hit.score, reverse=True)
        return scores[: max(1, top_k)]


class HybridRrfRetriever(Retriever):
    name = "hybrid"
    detail = "reciprocal rank fusion of TF-IDF, BM25, and dense MiniLM"

    def __init__(
        self,
        retrievers: Sequence[Retriever],
        rrf_k: int = 60,
        candidate_k: int = 50,
    ):
        self.retrievers = list(retrievers)
        self.rrf_k = rrf_k
        self.candidate_k = candidate_k

    def rank(self, query: str, top_k: int = DEFAULT_TOP_K) -> list[RetrievalHit]:
        scores: dict[int, float] = {}
        chunks: dict[int, Chunk] = {}
        for retriever in self.retrievers:
            ranked = retriever.rank(query, top_k=self.candidate_k)
            for rank, hit in enumerate(ranked, start=1):
                # Identify chunks by source and position so retriever dataclass
                # identity does not matter.
                key = (hit.chunk.source_id, hit.chunk.chunk_index)
                chunks[key] = hit.chunk
                scores[key] = scores.get(key, 0.0) + 1.0 / (self.rrf_k + rank)
        ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        return [
            RetrievalHit(chunk=chunks[key], score=float(score))
            for key, score in ordered[: max(1, top_k)]
        ]


class CrossEncoderReranker(Retriever):
    name = "hybrid_rerank"
    detail = "hybrid RRF top-20 candidates re-ranked by Xenova/ms-marco-MiniLM-L-6-v2"

    def __init__(
        self,
        base: Retriever,
        model_name: str = "Xenova/ms-marco-MiniLM-L-6-v2",
        candidate_k: int = 20,
    ):
        self.base = base
        self.candidate_k = candidate_k
        try:
            from fastembed.rerank.cross_encoder import TextCrossEncoder
        except ImportError as exc:
            raise RuntimeError(
                "Cross-encoder reranking requires the optional eval extras: "
                "pip install -r requirements-eval.txt"
            ) from exc
        self._model = TextCrossEncoder(model_name)

    def rank(self, query: str, top_k: int = DEFAULT_TOP_K) -> list[RetrievalHit]:
        candidates = self.base.rank(query, top_k=self.candidate_k)
        if not candidates:
            return []
        scores = list(self._model.rerank(query, [hit.chunk.text for hit in candidates]))
        reranked = [
            RetrievalHit(chunk=hit.chunk, score=float(score))
            for hit, score in zip(candidates, scores)
        ]
        reranked.sort(key=lambda hit: hit.score, reverse=True)
        return reranked[: max(1, top_k)]


def build_retriever(method: str, chunks: Sequence[Chunk]) -> Retriever:
    method = (method or "").strip().lower()
    tfidf = TfidfRetriever(chunks)
    if method == "tfidf":
        return tfidf
    if method == "bm25":
        return Bm25Retriever(chunks)
    if method == "dense":
        return DenseRetriever(chunks)
    if method == "hybrid":
        return HybridRrfRetriever(
            [tfidf, Bm25Retriever(chunks), DenseRetriever(chunks)]
        )
    if method in {"hybrid_rerank", "hybrid-rerank", "rerank"}:
        hybrid = HybridRrfRetriever(
            [tfidf, Bm25Retriever(chunks), DenseRetriever(chunks)]
        )
        return CrossEncoderReranker(hybrid)
    raise ValueError(
        "Unknown retrieval method {!r}; choose tfidf, bm25, dense, hybrid, "
        "or hybrid_rerank".format(method)
    )


class SearchableCorpus:
    """Minimal VectorStore-compatible adapter for the intent classifier."""

    def __init__(self, chunks: Sequence[Chunk], retriever: Retriever):
        self.chunks = list(chunks)
        self.retriever = retriever

    def search(self, query: str, top_k: int = 5, threshold: float = 0.0) -> list[ScoredChunk]:
        hits = self.retriever.rank(query, top_k=top_k)
        return [
            ScoredChunk(
                id=None,
                source_id=hit.chunk.source_id,
                chunk_index=hit.chunk.chunk_index,
                text=hit.chunk.text,
                score=float(hit.score),
            )
            for hit in hits
            if hit.score > threshold
        ]


def _dedupe_sources(hits: Sequence[RetrievalHit]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for hit in hits:
        if hit.chunk.source_id in seen:
            continue
        seen.add(hit.chunk.source_id)
        ordered.append(hit.chunk.source_id)
    return ordered


def _evidence_matches(text: str, evidence: str | None) -> bool:
    if not evidence:
        return False
    evidence_tokens = {
        token for token in tokenize(evidence) if token not in STOPWORDS and len(token) > 2
    }
    if not evidence_tokens:
        return False
    text_tokens = set(tokenize(text))
    overlap = len(evidence_tokens & text_tokens) / len(evidence_tokens)
    return overlap >= 0.80


def _dcg(rank: int | None) -> float:
    if rank is None or rank < 1:
        return 0.0
    return 1.0 / math.log2(rank + 1)


def evaluate_retrieval(
    questions: Sequence[GoldQuestion],
    retriever: Retriever,
    *,
    top_k: int = DEFAULT_TOP_K,
) -> dict[str, object]:
    rag_questions = [question for question in questions if question.route == Intent.RAG_QUERY.value]
    rows: list[dict[str, object]] = []
    for question in rag_questions:
        hits = retriever.rank(question.query, top_k=top_k)
        ranked_sources = _dedupe_sources(hits)
        rank = None
        for index, source in enumerate(ranked_sources, start=1):
            if source == question.source:
                rank = index
                break
        passage = any(
            _evidence_matches(hit.chunk.text, question.evidence) for hit in hits
        )
        rows.append(
            {
                "id": question.id,
                "query": question.query,
                "goldSource": question.source,
                "evidence": question.evidence,
                "rank": rank,
                "recall@1": 1.0 if rank == 1 else 0.0,
                "recall@3": 1.0 if rank is not None and rank <= 3 else 0.0,
                "recall@5": 1.0 if rank is not None and rank <= 5 else 0.0,
                "mrr": 1.0 / rank if rank else 0.0,
                "ndcg@5": _dcg(rank),
                "passage@5": 1.0 if passage else 0.0,
                "retrieved": [
                    {
                        "sourceId": hit.chunk.source_id,
                        "chunkIndex": hit.chunk.chunk_index,
                        "score": round(hit.score, 6),
                        "excerpt": hit.chunk.text[:260],
                    }
                    for hit in hits
                ],
            }
        )

    total = max(1, len(rows))
    return {
        "method": retriever.name,
        "detail": retriever.detail,
        "n": len(rows),
        "recall@1": sum(float(row["recall@1"]) for row in rows) / total,
        "recall@3": sum(float(row["recall@3"]) for row in rows) / total,
        "recall@5": sum(float(row["recall@5"]) for row in rows) / total,
        "mrr": sum(float(row["mrr"]) for row in rows) / total,
        "ndcg@5": sum(float(row["ndcg@5"]) for row in rows) / total,
        "passage@5": sum(float(row["passage@5"]) for row in rows) / total,
        "rows": rows,
    }


def evaluate_routes(
    questions: Sequence[GoldQuestion],
    chunks: Sequence[Chunk],
    *,
    rag_floor: float = IntentClassifier.rag_floor,
    coverage_floor: float = 0.5,
) -> dict[str, object]:
    classifier = IntentClassifier()
    classifier.rag_floor = rag_floor
    classifier.coverage_floor = coverage_floor
    searchable = SearchableCorpus(chunks, TfidfRetriever(chunks))
    rows: list[dict[str, object]] = []
    for question in questions:
        decision = classifier.classify(question.query, searchable)
        predicted = decision.intent.value
        rows.append(
            {
                "id": question.id,
                "query": question.query,
                "goldRoute": question.route,
                "predictedRoute": predicted,
                "reason": decision.reason,
                "score": round(decision.best_score, 6),
                "sourceId": decision.top_source_id,
            }
        )

    def rates(route: str) -> tuple[float, float, int, int, int]:
        true_positive = sum(
            row["goldRoute"] == route and row["predictedRoute"] == route for row in rows
        )
        false_positive = sum(
            row["goldRoute"] != route and row["predictedRoute"] == route for row in rows
        )
        false_negative = sum(
            row["goldRoute"] == route and row["predictedRoute"] != route for row in rows
        )
        precision = true_positive / max(1, true_positive + false_positive)
        recall = true_positive / max(1, true_positive + false_negative)
        return precision, recall, true_positive, false_positive, false_negative

    rag_precision, rag_recall, rag_tp, rag_fp, rag_fn = rates(Intent.RAG_QUERY.value)
    direct_precision, direct_recall, direct_tp, direct_fp, direct_fn = rates(
        Intent.DIRECT_LLM.value
    )
    correct = sum(row["goldRoute"] == row["predictedRoute"] for row in rows)
    return {
        "n": len(rows),
        "accuracy": correct / max(1, len(rows)),
        "ragPrecision": rag_precision,
        "ragRecall": rag_recall,
        "directPrecision": direct_precision,
        "directRecall": direct_recall,
        "confusion": {
            "ragTp": rag_tp,
            "ragFp": rag_fp,
            "ragFn": rag_fn,
            "directTp": direct_tp,
            "directFp": direct_fp,
            "directFn": direct_fn,
        },
        "rows": rows,
    }


def format_metrics_table(results: Sequence[dict[str, object]]) -> str:
    lines = [
        "| Retrieval | Recall@1 | Recall@3 | Recall@5 | MRR | nDCG@5 | Passage@5 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for result in results:
        lines.append(
            "| {method} | {r1:.3f} | {r3:.3f} | {r5:.3f} | {mrr:.3f} | {ndcg:.3f} | {passage:.3f} |".format(
                method=result["method"],
                r1=float(result["recall@1"]),
                r3=float(result["recall@3"]),
                r5=float(result["recall@5"]),
                mrr=float(result["mrr"]),
                ndcg=float(result["ndcg@5"]),
                passage=float(result["passage@5"]),
            )
        )
    return "\n".join(lines)
