import sqlite3
from pathlib import Path

import pytest

from contract_tracker.rag.index import EmbeddingModelMismatch, build_index
from contract_tracker.rag.retrieval import fts_query, fuse, search, stem
from tests.rag.helpers import ELEVATOR, SAAS, HashingEmbedder, ReverseReranker


@pytest.fixture
def contracts(tmp_path: Path) -> Path:
    folder = tmp_path / "avtal"
    folder.mkdir()
    (folder / "hiss.txt").write_text(ELEVATOR, encoding="utf-8")
    (folder / "saas.txt").write_text(SAAS, encoding="utf-8")
    (folder / "README.md").write_text("not a contract", encoding="utf-8")
    return folder


def test_index_mirrors_the_folder(contracts: Path, tmp_path: Path) -> None:
    index = tmp_path / "rag.sqlite3"
    first = build_index(index, [contracts], HashingEmbedder())
    assert sorted(first.added) == ["avtal/hiss.txt", "avtal/saas.txt"]
    assert first.chunks > 4

    again = build_index(index, [contracts], HashingEmbedder())
    assert (again.added, again.updated, again.unchanged) == ([], [], 2)

    (contracts / "hiss.txt").write_text(ELEVATOR.replace("24 månader", "36 månader"), encoding="utf-8")
    (contracts / "saas.txt").unlink()
    changed = build_index(index, [contracts], HashingEmbedder())
    assert changed.updated == ["avtal/hiss.txt"]
    assert changed.removed == ["avtal/saas.txt"]
    with sqlite3.connect(index) as connection:
        assert connection.execute("SELECT COUNT(*) FROM chunks WHERE document_id = 'avtal/saas.txt'").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM chunks_fts WHERE text LIKE '%Economic Area%'").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM chunks_fts WHERE text LIKE '%36 månader%'").fetchone()[0] == 1


def test_a_new_chunker_version_rechunks_unchanged_files(contracts: Path, tmp_path: Path) -> None:
    index = tmp_path / "rag.sqlite3"
    build_index(index, [contracts], None)
    with sqlite3.connect(index) as connection:
        connection.execute("UPDATE meta SET value = 'old' WHERE key = 'chunker'")
    report = build_index(index, [contracts], None)
    assert sorted(report.updated) == ["avtal/hiss.txt", "avtal/saas.txt"]


def test_an_index_cannot_mix_embedding_models(contracts: Path, tmp_path: Path) -> None:
    index = tmp_path / "rag.sqlite3"
    build_index(index, [contracts], HashingEmbedder("model-a"))
    with pytest.raises(EmbeddingModelMismatch):
        build_index(index, [contracts], HashingEmbedder("model-b"))
    with pytest.raises(EmbeddingModelMismatch):
        build_index(index, [contracts], None)


def test_keyword_search_finds_the_clause(contracts: Path, tmp_path: Path) -> None:
    index = tmp_path / "rag.sqlite3"
    build_index(index, [contracts], None)
    result = search(index, "Hur stort försäkringsbelopp har hissentreprenören?", k=3)
    assert result.mode == "lexical"
    assert result.note is not None  # the caller is told semantic search was not available
    assert "10 000 000 kr" in result.hits[0].text
    assert result.hits[0].document_id == "avtal/hiss.txt"


def test_hybrid_search_uses_both_rankings(contracts: Path, tmp_path: Path) -> None:
    index = tmp_path / "rag.sqlite3"
    embedder = HashingEmbedder()
    build_index(index, [contracts], embedder)
    result = search(index, "Where is customer data hosted?", k=3, embedder=embedder)
    assert result.mode == "hybrid"
    assert "European Economic Area" in result.hits[0].text
    assert result.hits[0].lexical_rank is not None and result.hits[0].dense_rank is not None


def test_the_reranker_decides_the_final_order(contracts: Path, tmp_path: Path) -> None:
    index = tmp_path / "rag.sqlite3"
    embedder = HashingEmbedder()
    build_index(index, [contracts], embedder)
    plain = search(index, "customer data export", k=20, embedder=embedder)
    reranked = search(index, "customer data export", k=20, embedder=embedder, reranker=ReverseReranker())
    assert reranked.reranked
    assert [hit.chunk_id for hit in reranked.hits] == [hit.chunk_id for hit in reversed(plain.hits)]


def test_search_refuses_an_embedder_the_index_was_not_built_with(contracts: Path, tmp_path: Path) -> None:
    index = tmp_path / "rag.sqlite3"
    build_index(index, [contracts], HashingEmbedder("model-a"))
    with pytest.raises(ValueError, match="model-a"):
        search(index, "garanti", embedder=HashingEmbedder("model-b"))


def test_search_never_writes_and_needs_an_index(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        search(tmp_path / "missing.sqlite3", "garanti")
    assert not (tmp_path / "missing.sqlite3").exists()


def test_question_text_cannot_inject_fts_syntax() -> None:
    query = fts_query('uppsägning" OR text:* NEAR(a b) "')
    assert query is not None
    assert all(term.startswith('"') for term in query.split(" OR "))
    assert fts_query("och är det") is None


def test_stemming_lets_inflected_words_meet() -> None:
    assert stem("uppsägningstiden") == stem("uppsägningstid") or "uppsägningstid".startswith(stem("uppsägningstiden"))
    assert stem("garantin")[:6] == "garant"
    assert stem("år") == "år"


def test_fusion_rewards_agreement() -> None:
    fused = dict(fuse([["a", "b", "c"], ["b", "c", "a"]]))
    assert fused["b"] > fused["a"] > 0
    assert list(dict(fuse([["x"], ["y"]]))) == ["x", "y"]  # ties break by id, so results are stable
