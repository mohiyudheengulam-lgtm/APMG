import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest

from agent_on_duty.extraction import extract
from agent_on_duty.extraction.extract import DocType, OCRStatus, classify


@pytest.fixture(autouse=True)
def clear_ocr_language_cache():
    extract._ocr_language.cache_clear()
    yield
    extract._ocr_language.cache_clear()


@pytest.mark.parametrize(("listing", "expected"), [
    ("List of available languages (2):\ndeu\neng\n", "deu+eng"),
    ("List of available languages (1):\ndeu\n", "deu"),
    ("List of available languages (2):\neng\nosd\n", "eng"),
    ("", None),
])
def test_ocr_language_uses_available_preferred_packs(monkeypatch, listing, expected):
    monkeypatch.setattr(
        extract.subprocess, "run",
        lambda *args, **kwargs: SimpleNamespace(stdout=listing, returncode=0),
    )

    assert extract._ocr_language() == expected


def test_ocr_language_falls_back_when_discovery_fails(monkeypatch):
    def fail(*args, **kwargs):
        raise subprocess.TimeoutExpired("tesseract", 15)

    monkeypatch.setattr(extract.subprocess, "run", fail)
    assert extract._ocr_language() is None


def test_ocr_language_falls_back_on_nonzero_exit(monkeypatch):
    monkeypatch.setattr(
        extract.subprocess, "run",
        lambda *args, **kwargs: SimpleNamespace(stdout="deu\neng\n", returncode=1),
    )
    assert extract._ocr_language() is None


class FakePixmap:
    def save(self, path):
        Path(path).write_bytes(b"image")


class FakePage:
    def get_pixmap(self, dpi):
        return FakePixmap()


def test_ocr_page_passes_available_languages_to_tesseract(monkeypatch):
    calls = []
    monkeypatch.setattr(extract.shutil, "which", lambda _: "/usr/bin/tesseract")
    monkeypatch.setattr(extract, "_ocr_language", lambda: "deu+eng")
    monkeypatch.setattr(
        extract.subprocess, "run",
        lambda args, **kwargs: calls.append(args) or SimpleNamespace(returncode=0, stdout="Text", stderr=""),
    )

    text, status, error = extract._ocr_page(FakePage())

    assert (text, status, error) == ("Text", OCRStatus.SUCCEEDED, None)
    assert calls[0][-2:] == ["-l", "deu+eng"]


class TextOnlyPage:
    def get_text(self, kind):
        return {"blocks": []}


def test_scanned_invoice_classification_uses_earliest_type_mention():
    text = (
        "Rechnung RE-2026-10467\n"
        "Based on your purchase order PO-2026-004827 and our Master Supply Agreement MSA-1."
    )
    assert classify(TextOnlyPage(), text)[0] == DocType.INVOICE


def test_scanned_classification_resolves_equal_positions_by_pattern_order(monkeypatch):
    monkeypatch.setattr(extract, "TITLE_PATTERNS", [
        (re.compile("document", re.I), DocType.MSA),
        (re.compile("document", re.I), DocType.INVOICE),
    ])
    assert classify(TextOnlyPage(), "Document")[0] == DocType.MSA


def test_scanned_classification_rejects_unrecognised_text():
    with pytest.raises(ValueError, match="unrecognised document type"):
        classify(TextOnlyPage(), "nothing recognisable here")


def _has_tesseract_language(language):
    executable = shutil.which("tesseract")
    if not executable:
        return False
    try:
        result = subprocess.run(
            [executable, "--list-langs"], capture_output=True, text=True, timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0 and language in result.stdout.split()


@pytest.mark.skipif(not shutil.which("tesseract"), reason="tesseract not installed")
def test_mixed_invoice_keeps_native_text_and_ocr_page_evidence(tmp_path):
    if not _has_tesseract_language("deu"):
        pytest.skip("German Tesseract language pack not installed")

    image_source = pymupdf.open()
    image_source_page = image_source.new_page()
    image_source_page.insert_text((72, 100), "Rechnung München", fontsize=24)
    pixmap = image_source_page.get_pixmap(dpi=300)

    document = pymupdf.open()
    native_page = document.new_page()
    native_page.insert_text((72, 72), "Invoice RE-2026-10467", fontsize=18)
    native_page.insert_text((72, 100), "Purchase order PO-2026-004827", fontsize=12)
    image_page = document.new_page(width=native_page.rect.width, height=native_page.rect.height)
    image_page.insert_image(image_page.rect, pixmap=pixmap)
    pdf = tmp_path / "mixed-invoice.pdf"
    document.save(pdf)
    document.close()
    image_source.close()

    extracted = extract.extract_document(pdf)

    assert extracted.doc_type == DocType.INVOICE
    assert len(extracted.pages) == 2
    assert not extracted.pages[0].ocr
    assert extracted.pages[0].ocr_status == OCRStatus.NOT_REQUIRED
    assert extracted.pages[1].ocr and extracted.pages[1].image_only
    assert extracted.pages[1].ocr_status == OCRStatus.SUCCEEDED
    assert "Rechnung" in extracted.pages[1].text
    assert "München" in extracted.pages[1].text
