"""Local models for semantic search: an embedder that turns text into vectors, and a reranker that rescores pairs.

Both run on this machine through fastembed (ONNX, no GPU, no API key), so contract text is never sent anywhere to be
searched. Both are multilingual: a Swedish question finds the clause in an English contract. fastembed is optional;
without it the index falls back to keyword search and says so.
"""

import importlib
import math
from array import array
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol

DEFAULT_MODEL = "intfloat/multilingual-e5-large"
DEFAULT_RERANKER = "jinaai/jina-reranker-v2-base-multilingual"
CACHE_DIR = Path.home() / ".cache" / "contract-tracker" / "fastembed"


class EmbeddingsUnavailable(Exception):
    pass


class Embedder(Protocol):
    @property
    def name(self) -> str: ...

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class Reranker(Protocol):
    @property
    def name(self) -> str: ...

    def score(self, query: str, texts: Sequence[str]) -> list[float]: ...


def _fastembed() -> Any:
    try:
        return importlib.import_module("fastembed")
    except ImportError as error:
        raise EmbeddingsUnavailable(
            "fastembed is not installed; run: uv pip install --python .venv/bin/python fastembed"
        ) from error


class FastEmbedEmbedder:
    def __init__(self, model: str = DEFAULT_MODEL, cache_dir: Path = CACHE_DIR) -> None:
        self._model = _fastembed().TextEmbedding(model, cache_dir=str(cache_dir))
        self._name = model
        # E5 models were trained with these prefixes and rank noticeably worse without them.
        self._query_prefix, self._passage_prefix = ("query: ", "passage: ") if "e5" in model.lower() else ("", "")

    @property
    def name(self) -> str:
        return self._name

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [[float(value) for value in vector] for vector in self._model.embed([self._passage_prefix + text for text in texts])]

    def embed_query(self, text: str) -> list[float]:
        return [float(value) for value in next(iter(self._model.embed([self._query_prefix + text])))]


class FastEmbedReranker:
    def __init__(self, model: str = DEFAULT_RERANKER, cache_dir: Path = CACHE_DIR) -> None:
        _fastembed()
        cross_encoder: Any = importlib.import_module("fastembed.rerank.cross_encoder")
        self._model = cross_encoder.TextCrossEncoder(model, cache_dir=str(cache_dir))
        self._name = model

    @property
    def name(self) -> str:
        return self._name

    def score(self, query: str, texts: Sequence[str]) -> list[float]:
        return [float(value) for value in self._model.rerank(query, list(texts))]


def normalized(vector: Sequence[float]) -> list[float]:
    length = math.sqrt(sum(value * value for value in vector))
    return [value / length for value in vector] if length else list(vector)


def to_blob(vector: Sequence[float]) -> bytes:
    return array("f", normalized(vector)).tobytes()


def from_blob(blob: bytes) -> array[float]:
    values = array("f")
    values.frombytes(blob)
    return values


def dot(left: Sequence[float], right: Sequence[float]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True))
