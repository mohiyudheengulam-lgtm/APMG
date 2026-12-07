"""Path A sends chunks to Ollama in batches, and the result is the same as sending them all at once. No Ollama needed."""

import numpy as np
import pytest

from agent_on_duty.extraction.extract import (
    DocType,
    ExtractedDocument,
    ExtractedPackage,
    PageText,
)
from agent_on_duty.retrieval import path_a
from agent_on_duty.retrieval.path_a import OllamaUnavailableError, PathAIndex


class FakeOllama:
    """Stands in for ollama.embed: records each request and gives every text its own fixed vector."""

    def __init__(self):
        self.requests = []

    def embed(self, model, input):
        self.requests.append(list(input))
        return type("Resp", (), {"embeddings": [self.vector(t) for t in input]})()

    @staticmethod
    def vector(text):
        rng = np.random.default_rng(sum(map(ord, text)) * 7919 + len(text))
        return rng.standard_normal(8).tolist()


def unbatched(texts, prefix):
    """What the old code did: one request with everything, then normalise."""
    vecs = np.array([FakeOllama.vector(prefix + t) for t in texts], dtype="float32")
    path_a.faiss.normalize_L2(vecs)
    return vecs


@pytest.fixture
def fake(monkeypatch):
    f = FakeOllama()
    monkeypatch.setattr(path_a.ollama, "embed", f.embed)
    return f


@pytest.mark.parametrize("n", [1, 31, 32, 33, 64, 100])
def test_batches_split_and_order_kept(fake, n):
    texts = [f"chunk number {i}" for i in range(n)]
    vecs = path_a._embed(texts, "search_document: ")
    # Every request is at most EMBED_BATCH chunks, nothing is lost or sent twice, order is kept.
    assert all(len(r) <= path_a.EMBED_BATCH for r in fake.requests)
    assert len(fake.requests) == -(-n // path_a.EMBED_BATCH)
    assert [t for r in fake.requests for t in r] == ["search_document: " + t for t in texts]
    # Same vectors as the old send-everything-at-once code.
    np.testing.assert_array_equal(vecs, unbatched(texts, "search_document: "))
    assert vecs.shape == (n, 8) and vecs.dtype == np.float32


def test_query_is_one_request(fake):
    path_a._embed(["unit price of item 10"], "search_query: ")
    assert fake.requests == [["search_query: unit price of item 10"]]


def test_big_package_builds_same_index(fake, tmp_path):
    """A package with many chunks: index has one vector per chunk, matching the unbatched vectors."""
    words = " ".join(f"word{i}" for i in range(20000))  # ~44 chunks of 500 tokens with 50 overlap
    doc = ExtractedDocument(filename="CONTRACT.pdf", doc_type=DocType.INVOICE, pages=[PageText(page=1, text=words)])
    stats = PathAIndex.build_docs(ExtractedPackage(package_id="big", documents=[doc]), tmp_path, name="big")
    ix = PathAIndex.load(tmp_path)
    assert stats["chunks"] == ix.index.ntotal == len(ix.chunks) > path_a.EMBED_BATCH
    assert len(fake.requests) > 1
    stored = ix.index.reconstruct_n(0, ix.index.ntotal)
    np.testing.assert_array_equal(stored, unbatched([c.text for c in ix.chunks], "search_document: "))


def test_ollama_down_mid_build_still_clear(monkeypatch):
    """If Ollama stops between batches, the fix #2 message still appears."""
    f = FakeOllama()

    def embed(model, input):
        if f.requests:
            raise ConnectionError("Failed to connect to Ollama.")
        return f.embed(model, input)

    monkeypatch.setattr(path_a.ollama, "embed", embed)
    with pytest.raises(OllamaUnavailableError, match="Ollama isn't running"):
        path_a._embed([f"c{i}" for i in range(40)], "search_document: ")


def test_settings_unchanged():
    assert (path_a.CHUNK_TOKENS, path_a.OVERLAP, path_a.TOP_K, path_a.EMBED_MODEL) == (500, 50, 5, "nomic-embed-text")


def test_no_texts_no_request(fake):
    assert path_a._embed([], "search_document: ").shape == (0, path_a.EMBED_DIM)
    assert fake.requests == []
