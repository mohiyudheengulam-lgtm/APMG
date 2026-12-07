"""Guards the fixed Path A experiment settings and the page segments. No Ollama needed.

If one of these fails after a change, the research settings (500-token chunks, 50 overlap, top 5) were changed:
check with the team first (docs/TEAM_MANUAL.md)."""

import numpy as np

from agent_on_duty.extraction.extract import (
    DocType,
    ExtractedDocument,
    ExtractedPackage,
    PageText,
)
from agent_on_duty.retrieval import path_a
from agent_on_duty.retrieval.corpus import count_tokens, segments
from agent_on_duty.retrieval.path_a import Chunk, MultiIndex, chunk_segment


def words(n, start=0):
    return " ".join(f"w{i}" for i in range(start, start + n))


def test_settings_are_the_experiment_controls():
    assert (path_a.CHUNK_TOKENS, path_a.OVERLAP, path_a.TOP_K) == (500, 50, 5)
    assert path_a.EMBED_MODEL == "nomic-embed-text"


def test_empty_text_gives_no_chunks():
    assert chunk_segment("") == [] and chunk_segment("   \n ") == []


def test_short_text_is_one_chunk_unchanged():
    assert chunk_segment("Unit price 12.00 EUR.") == ["Unit price 12.00 EUR."]


def test_exactly_500_tokens_is_one_chunk():
    assert chunk_segment(words(500)) == [words(500)]


def test_chunks_are_500_tokens_with_50_overlap():
    chunks = chunk_segment(words(1000))
    assert [count_tokens(c) for c in chunks] == [500, 500, 100]
    assert chunks[0].split()[-50:] == chunks[1].split()[:50]  # the last 50 tokens repeat at the next start
    assert chunks[1].split()[0] == "w450" and chunks[2].split()[0] == "w900"
    assert chunks[-1].split()[-1] == "w999"  # nothing lost at the end


def test_chunk_keeps_original_text_between_tokens():
    text = "Clause 4.2:\n  fuel surcharge  max. 2%"
    assert chunk_segment(text) == [text]


def _pkg(pages):
    return ExtractedPackage(package_id="PKG-T", documents=[ExtractedDocument(
        filename="INV-1.pdf", doc_type=DocType.INVOICE, pages=[PageText(page=i, text=t) for i, t in pages])])


def test_segments_one_per_page_blank_pages_skipped():
    segs = segments(_pkg([(1, "  Invoice INV-1  "), (2, "   "), (3, "Total 590.00")]))
    assert [(s.document, s.page, s.text) for s in segs] == [("INV-1.pdf", 1, "Invoice INV-1"), ("INV-1.pdf", 3, "Total 590.00")]
    assert segs[0].doc_type == DocType.INVOICE


class FakeIndex:
    def __init__(self, name, scores):
        self.chunks = [Chunk(chunk_id=i, document=name, page=1, text=f"{name}-{i}") for i in range(len(scores))]
        self.scores = scores

    def search_scored(self, qvec, k):
        return sorted(zip(self.scores, self.chunks), key=lambda h: -h[0])[:k]


def test_multiindex_returns_global_top5(monkeypatch):
    monkeypatch.setattr(path_a, "_embed", lambda texts, prefix: np.zeros((1, 4), dtype="float32"))
    ix = MultiIndex([FakeIndex("PKG", [0.9, 0.5, 0.1]), FakeIndex("MSA", [0.8, 0.7, 0.6, 0.4, 0.3])])
    hits = ix.search("fuel surcharge")
    assert len(hits) == 5
    assert [c.text for c in hits] == ["PKG-0", "MSA-0", "MSA-1", "MSA-2", "PKG-1"]
