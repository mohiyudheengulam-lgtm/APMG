from agent_on_duty import pipeline


def test_pipeline_generates_navigable_bundle_with_source_metadata(packages, library, tmp_path):
    package = packages[0]
    index_root = tmp_path / "index"

    stats = pipeline.prepare(package, "B", index_root, lib=library)
    bundle = pipeline.retrieval_for(package, "B", index_root, lib=library).bundle
    index_text = bundle.read("index.md")
    invoice = bundle.read("invoice.md")
    metadata = bundle.meta("invoice.md")

    assert "[Invoice](invoice.md)" in index_text
    assert metadata["source_document"].endswith(".pdf")
    assert metadata["pages"]
    assert len(metadata["ocr_pages"]) == len(metadata["pages"])
    assert "Source file (use as `document` field)" in invoice
    assert stats["ocr_metrics"]["total_documents_processed"] > 0


def test_prepare_skips_extraction_for_unchanged_sources(packages, library, tmp_path, monkeypatch):
    package = packages[0]
    index_root = tmp_path / "index"
    first = pipeline.prepare(package, "B", index_root, lib=library)

    def unexpected_extraction(*args, **kwargs):
        raise AssertionError("unchanged package should use cached bundle")

    monkeypatch.setattr(pipeline, "extract_package", unexpected_extraction)

    assert pipeline.prepare(package, "B", index_root, lib=library) == first


def test_prepare_rebuilds_after_source_pdf_changes(packages, library, tmp_path, monkeypatch):
    package = packages[0]
    index_root = tmp_path / "index"
    pipeline.prepare(package, "B", index_root, lib=library)
    pdf = next(package.glob("*.pdf"))
    pdf.write_bytes(pdf.read_bytes() + b"\n% source changed\n")
    original = pipeline.extract_package
    calls = []

    def tracked_extraction(source):
        calls.append(source)
        return original(source)

    monkeypatch.setattr(pipeline, "extract_package", tracked_extraction)

    pipeline.prepare(package, "B", index_root, lib=library)

    assert calls == [package]
