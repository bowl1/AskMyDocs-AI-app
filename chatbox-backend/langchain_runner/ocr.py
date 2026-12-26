"""用本机 Tesseract 识别扫描页；图片不会发送给任何外部服务。"""
import logging
import os
import re
import shutil
import subprocess
import time
from functools import lru_cache

import pypdfium2
from pypdfium2 import raw

from .extraction import _pdfium_lock

logger = logging.getLogger(__name__)
LANGUAGES = ("dan", "eng", "chi_sim")
MAX_OCR_PAGES = 30
# 小于浏览器 300 秒的上传超时，给后面的 embedding 留出时间。
MAX_SECONDS = 180
MIN_DPI, MAX_DPI = 150, 300
# 限制渲染像素，避免超大页面占满内存。
MAX_SIDE = 3600
_CJK = r"[\u3000-\u303f\u4e00-\u9fff\uff00-\uffef]"


@lru_cache(maxsize=1)
def installed_languages():
    """返回可用的语言；没有安装 Tesseract 时返回空元组。"""
    if not shutil.which("tesseract"):
        return ()
    listed = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=10).stdout.split()
    return tuple(language for language in LANGUAGES if language in listed)


def _needs_ocr(page, text):
    size = len(re.sub(r"\s", "", text))
    if size >= 200:
        return False
    objects = list(page.get_objects(max_depth=3))
    if size < 20:
        # 空白页没有任何对象，不必识别。
        return any(item.type != raw.FPDF_PAGEOBJ_TEXT for item in objects)
    # 扫描软件常在整页图片上加一行水印或页眉，不能因此当成正常文字页。
    area = page.get_width() * page.get_height()
    for item in objects:
        if item.type == raw.FPDF_PAGEOBJ_IMAGE:
            left, bottom, right, top = item.get_bounds()
            if (right - left) * (top - bottom) >= .5 * area:
                return True
    return False


def _render(page):
    # 沿用扫描图自身的分辨率；放大低分辨率图片会更慢，也更容易认错。
    dpi = MAX_DPI
    for item in page.get_objects(max_depth=3):
        if item.type == raw.FPDF_PAGEOBJ_IMAGE:
            left, bottom, right, top = item.get_bounds()
            side = max(right - left, top - bottom)
            # 只参考占据页面大部分的图片；横放时像素宽高会对调，因此比较长边。
            if side >= .5 * max(page.get_width(), page.get_height()):
                dpi = 72 * max(item.get_px_size()) / side
                break
    scale = min(max(MIN_DPI, min(MAX_DPI, dpi)) / 72, MAX_SIDE / max(page.get_width(), page.get_height()))
    return page.render(scale=scale, grayscale=True).to_pil().convert("L"), round(scale * 72)


def clean_ocr(text):
    # Tesseract 会在中文字之间插入空格，影响关键词检索和摘录核对。
    text = re.sub(rf"(?<={_CJK})[ \t]+(?={_CJK})", "", text.replace("\f", ""))
    # 普通页的文字没有空行；去掉 OCR 的段间空行，否则入库时会切成大量过短的块。
    return re.sub(r"\n\s*\n", "\n", text).strip()


def _tesseract(image, dpi, languages, mode, timeout):
    # 线上只有少量 CPU，单线程反而更快，也不会拖慢正在进行的问答。
    return subprocess.run(["tesseract", "stdin", "stdout", "-l", languages, "--dpi", str(dpi), "--psm", mode],
                          input=b"P5 %d %d 255\n" % image.size + image.tobytes(), capture_output=True,
                          timeout=max(1, timeout), env={**os.environ, "OMP_THREAD_LIMIT": "1"})


def _choose_languages(script, languages):
    # 三种语言一起识别时，å、ø 和中文常被认成相近的英文字母；先判断文字类型再选择。
    wanted = {"Latin": ("dan", "eng"), "Han": ("chi_sim", "eng"), "Japanese": ("chi_sim", "eng")}.get(script, languages)
    return "+".join([language for language in wanted if language in languages] or languages)


def _recognize(image, dpi, languages, deadline):
    # 字数太少时无法判断方向和文字类型，此时按原方向并使用全部语言。
    found = _tesseract(image, dpi, "osd", "0", deadline - time.monotonic()).stdout.decode(errors="replace")
    rotate, script = re.search(r"Rotate: (\d+)", found), re.search(r"Script: (\w+)", found)
    if rotate and int(rotate.group(1)):
        image = image.rotate(-int(rotate.group(1)), expand=True, fillcolor=255)
    result = _tesseract(image, dpi, _choose_languages(script and script.group(1), languages), "3", deadline - time.monotonic())
    if result.returncode:
        logger.warning("Tesseract failed: %s", result.stderr.decode(errors="replace")[-300:])
        return ""
    return clean_ocr(result.stdout.decode("utf-8", errors="replace"))


def read_scanned_pages(file_bytes, pages):
    """返回 {页码: 识别出的文字}，只处理几乎没有文字的页。"""
    with _pdfium_lock:
        pdf = pypdfium2.PdfDocument(file_bytes)
        try:
            scanned = [index for index, text in enumerate(pages) if _needs_ocr(pdf[index], text)]
        finally:
            pdf.close()
    if not scanned:
        return {}
    languages = installed_languages()
    if not languages:
        logger.warning("Tesseract is not installed; %s scanned pages were not read", len(scanned))
        return {}
    # 明确拒绝，不能只读一部分却让用户以为读完了。
    if len(scanned) > MAX_OCR_PAGES:
        raise ValueError(f"This PDF has {len(scanned)} scanned pages. The demo limit is {MAX_OCR_PAGES}.")
    deadline = time.monotonic() + MAX_SECONDS
    result = {}
    for index in scanned:
        # 每次只渲染一页；识别时不占用 PDFium 锁。
        with _pdfium_lock:
            pdf = pypdfium2.PdfDocument(file_bytes)
            try:
                image, dpi = _render(pdf[index])
            finally:
                pdf.close()
        try:
            text = _recognize(image, dpi, languages, deadline)
        except subprocess.TimeoutExpired:
            raise ValueError("Reading the scanned pages took too long. Try a PDF with fewer pages.") from None
        if len(text) > len(pages[index].strip()):
            result[index + 1] = text
    return result
