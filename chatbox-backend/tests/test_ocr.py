import re
import subprocess
from io import BytesIO

import pypdfium2
import pytest
from PIL import Image

from evaluation.fixtures import DEFAULT_DATASET, document_bytes, load_dataset
from langchain_runner import ocr
from langchain_runner.extraction import extract_pages

needs_tesseract = pytest.mark.skipif("eng" not in ocr.installed_languages(), reason="Tesseract is not installed")


def image_pdf(images):
    output = BytesIO()
    images[0].save(output, "PDF", resolution=200, save_all=True, append_images=images[1:])
    return output.getvalue()


@pytest.fixture(scope="module")
def gdpr():
    corpus, _ = load_dataset()
    data = document_bytes(next(doc for doc in corpus["documents"] if doc["id"] == "gdpr"), DEFAULT_DATASET)
    pdf = pypdfium2.PdfDocument(data)
    image = pdf[0].render(scale=200 / 72, grayscale=True).to_pil().convert("L")
    pdf.close()
    return data, image


def words(text):
    return re.findall(r"[a-z]{3,}", text.lower())


@needs_tesseract
@pytest.mark.parametrize("turn", [0, 90, 180])
def test_scanned_page_is_read(gdpr, turn):
    data, image = gdpr
    scan = image_pdf([image.rotate(turn, expand=True)])
    assert extract_pages(scan) == [""]
    text = ocr.read_scanned_pages(scan, [""])[1]
    expected = set(words(extract_pages(data)[0]))
    assert len(expected & set(words(text))) / len(expected) > .95


def test_languages_follow_the_detected_script():
    installed = ("dan", "eng", "chi_sim")
    assert ocr._choose_languages("Latin", installed) == "dan+eng"
    assert ocr._choose_languages("Han", installed) == "chi_sim+eng"
    assert ocr._choose_languages(None, installed) == "dan+eng+chi_sim"
    assert ocr._choose_languages("Han", ("eng",)) == "eng"


def test_text_and_blank_pages_skip_ocr(gdpr, monkeypatch):
    monkeypatch.setattr(ocr, "_recognize", lambda *args: pytest.fail("OCR should not run"))
    data, _ = gdpr
    assert ocr.read_scanned_pages(data, extract_pages(data)) == {}
    blank = pypdfium2.PdfDocument.new()
    blank.new_page(595, 842)
    output = BytesIO()
    blank.save(output)
    assert ocr.read_scanned_pages(output.getvalue(), [""]) == {}


def test_watermarked_scan_is_read_but_shorter_result_is_ignored(monkeypatch):
    scan = image_pdf([Image.new("L", (800, 1100), 255)] * 2)
    watermark = "Scanned with a phone scanner app"
    monkeypatch.setattr(ocr, "installed_languages", lambda: ("eng",))
    results = iter([watermark + " and the full page text", "?"])
    monkeypatch.setattr(ocr, "_recognize", lambda *args: next(results))
    assert ocr.read_scanned_pages(scan, [watermark, watermark]) == {1: watermark + " and the full page text"}


def test_limits_are_reported_instead_of_reading_part(monkeypatch):
    scan = image_pdf([Image.new("L", (80, 110), 255)] * 2)
    monkeypatch.setattr(ocr, "installed_languages", lambda: ("eng",))
    monkeypatch.setattr(ocr, "MAX_OCR_PAGES", 1)
    with pytest.raises(ValueError, match="2 scanned pages"):
        ocr.read_scanned_pages(scan, ["", ""])
    monkeypatch.setattr(ocr, "MAX_OCR_PAGES", 2)

    def slow(*args):
        raise subprocess.TimeoutExpired("tesseract", 1)
    monkeypatch.setattr(ocr, "_recognize", slow)
    with pytest.raises(ValueError, match="too long"):
        ocr.read_scanned_pages(scan, ["", ""])


def test_missing_tesseract_leaves_pages_unread(monkeypatch):
    monkeypatch.setattr(ocr, "installed_languages", lambda: ())
    assert ocr.read_scanned_pages(image_pdf([Image.new("L", (80, 110), 255)]), [""]) == {}


def test_chinese_spacing_and_blank_lines_are_removed():
    assert ocr.clean_ocr("客 户 可 在 30 天 内 退 货 。\n\n\n\nReturn within 30 days\f") == "客户可在 30 天内退货。\nReturn within 30 days"
