import json
from pathlib import Path

import pytest
import yaml

from agent_on_duty import pipeline
from agent_on_duty.agent.react import PathBTools
from agent_on_duty.extraction.extract import DocType, ExtractedDocument, OCRStatus, PageText
from agent_on_duty.retrieval.path_b import PathBBundle, _text_concept, convert_contract


def _msa(text: str) -> ExtractedDocument:
    return ExtractedDocument(
        filename="contract.pdf", doc_type=DocType.MSA, pages=[PageText(page=1, text=text)]
    )


def test_read_tool_reads_and_parses_a_concept_once(tmp_path, monkeypatch):
    concept = tmp_path / "invoice.md"
    concept.write_text("---\ntype: invoice\nsource_document: invoice.pdf\npages: [1]\n---\n# Invoice\n")
    original = Path.read_text
    reads = []

    def counted_read(path, *args, **kwargs):
        if path == concept:
            reads.append(path)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", counted_read)
    tools = PathBTools(PathBBundle(tmp_path))

    text, seen = tools.call("read", {"path": "invoice.md"})

    assert "# Invoice" in text
    assert ("invoice.pdf", 1) in seen
    assert reads == [concept]


def test_json_array_path_normalization_is_workstation_only(tmp_path):
    concept = tmp_path / "invoice.md"
    concept.write_text("# Invoice\n")
    bundle = PathBBundle(tmp_path)
    args = {"paths": '["invoice.md"]'}

    workstation = PathBTools(bundle, normalize_json_path_arrays=True)
    text, _ = workstation.call("read", args)
    assert "# Invoice" in text

    benchmark = PathBTools(bundle)
    with pytest.raises(FileNotFoundError, match=r"\[\"invoice.md\"\]"):
        benchmark.call("read", args)


def test_json_array_path_normalization_rejects_invalid_arrays(tmp_path):
    tools = PathBTools(PathBBundle(tmp_path), normalize_json_path_arrays=True)

    for value in ('[not json', '["invoice.md", 3]'):
        with pytest.raises(ValueError):
            tools.call("read", {"paths": value})

    with pytest.raises(ValueError, match="give 'paths'"):
        tools.call("read", {"paths": "[]"})


def test_retrieval_factory_enables_normalization_only_for_workstation(tmp_path):
    package_dir = tmp_path / "package"
    bundle_dir = tmp_path / "index" / "B" / package_dir.name
    bundle_dir.mkdir(parents=True)
    (bundle_dir / "build.json").write_text(json.dumps({"contracts": []}))

    benchmark = pipeline.retrieval_for(package_dir, "B", tmp_path / "index", lib=tmp_path / "library")
    workstation = pipeline.retrieval_for(
        package_dir, "B", tmp_path / "index", lib=tmp_path / "library", workstation=True,
    )

    assert not benchmark.normalize_json_path_arrays
    assert workstation.normalize_json_path_arrays


def test_cached_metadata_refreshes_when_concept_changes(tmp_path):
    concept = tmp_path / "invoice.md"
    concept.write_text("---\ntype: invoice\n---\n# Invoice\n")
    bundle = PathBBundle(tmp_path)
    assert bundle.meta("invoice.md")["type"] == "invoice"

    concept.write_text("---\ntype: purchase_order\n---\n# Purchase Order\n")

    assert bundle.meta("invoice.md")["type"] == "purchase_order"


def test_ocr_failure_metadata_survives_okf_conversion():
    page = PageText(
        page=2, text="", ocr=True, ocr_status=OCRStatus.FAILED,
        ocr_error="Tesseract exited with status 1", image_only=True,
    )
    doc = ExtractedDocument(filename="scan.pdf", doc_type=DocType.MSA, pages=[page])

    concept = _text_concept(doc, "Agreement")
    meta = yaml.safe_load(concept.split("---", 2)[1])

    assert meta["ocr_pages"] == [{
        "page": 2, "triggered": True, "status": "failed",
        "error": "Tesseract exited with status 1", "blank": False, "image_only": True,
    }]


def test_contract_rebuild_removes_stale_concept_files(tmp_path):
    output = tmp_path / "contract"
    convert_contract(_msa("1. PRICE TERMS\nPrices remain fixed."), output)
    assert list((output / "msa").glob("*price_terms*.md"))

    convert_contract(_msa("2. DELIVERY TERMS\nDelivery is scheduled."), output)

    assert not list((output / "msa").glob("*price_terms*.md"))
    assert list((output / "msa").glob("*delivery_terms*.md"))
