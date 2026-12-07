from types import SimpleNamespace

from agent_on_duty.extraction import extract
from agent_on_duty.extraction.extract import DocType, ExtractedDocument, OCRStatus, ocr_report


class FakePixmap:
    def save(self, path):
        open(path, "wb").close()


class FakePage:
    number = 0

    def __init__(self, images=True, drawings=False):
        self.images, self.drawings = images, drawings

    def get_text(self, kind):
        return ""

    def get_images(self, full=True):
        return [("image",)] if self.images else []

    def get_drawings(self):
        return [{}] if self.drawings else []

    def get_pixmap(self, dpi):
        return FakePixmap()


def test_missing_tesseract_is_reported_as_skipped(monkeypatch):
    monkeypatch.setattr(extract.shutil, "which", lambda _: None)

    page = extract._page_texts([FakePage()])[0]
    metrics = ocr_report([ExtractedDocument(filename="scan.pdf", doc_type=DocType.MSA, pages=[page])])

    assert page.ocr and page.image_only
    assert page.ocr_status == OCRStatus.SKIPPED
    assert page.ocr_error == "Tesseract executable not found"
    assert metrics["ocr_triggered_pages"] == 1
    assert metrics["ocr_skipped_pages"] == 1
    assert metrics["documents_affected_by_ocr_failures"] == 1
    assert metrics["evidence_loss_percent"] == 100


def test_nonzero_tesseract_exit_is_a_failure(monkeypatch):
    monkeypatch.setattr(extract.shutil, "which", lambda _: "/usr/bin/tesseract")
    monkeypatch.setattr(
        extract.subprocess, "run",
        lambda *args, **kwargs: SimpleNamespace(returncode=1, stdout="", stderr="OCR engine failed"),
    )

    page = extract._page_texts([FakePage()])[0]

    assert page.ocr_status == OCRStatus.FAILED
    assert page.ocr_error == "OCR engine failed"
    assert not page.text


def test_successful_ocr_text_and_status_are_preserved(monkeypatch):
    monkeypatch.setattr(extract.shutil, "which", lambda _: "/usr/bin/tesseract")
    monkeypatch.setattr(
        extract.subprocess, "run",
        lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout=" Scanned invoice text ", stderr=""),
    )

    page = extract._page_texts([FakePage()])[0]
    document = ExtractedDocument(filename="scan.pdf", doc_type=DocType.MSA, pages=[page])
    metrics = ocr_report([document])

    assert page.text == " Scanned invoice text "
    assert page.ocr_status == OCRStatus.SUCCEEDED
    assert metrics["ocr_successful_pages"] == 1
    assert metrics["ocr_success_rate_percent"] == 100
    assert metrics["evidence_lost_pages"] == 0


def test_blank_page_is_detected_without_attempting_ocr(monkeypatch):
    monkeypatch.setattr(extract, "_ocr_page", lambda _: (_ for _ in ()).throw(AssertionError("unexpected OCR")))

    page = extract._page_texts([FakePage(images=False)])[0]

    assert page.blank
    assert not page.ocr
    assert page.ocr_status == OCRStatus.NOT_REQUIRED


def test_empty_success_cannot_be_counted_as_ocr_success():
    page = extract.PageText(page=1, text="", ocr_status=OCRStatus.SUCCEEDED)

    assert page.ocr
    assert page.ocr_status == OCRStatus.FAILED
    assert page.ocr_error == "OCR was marked successful without readable text"
