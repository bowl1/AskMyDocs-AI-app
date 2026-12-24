"""逐页提取正文。pypdf 会把字距微调误判成空格，把 "Article" 拆成 "Ar ticle"。"""
from threading import Lock

import pypdfium2

# PDFium 不是线程安全的，同一进程内必须串行调用。
_pdfium_lock = Lock()


def extract_pages(file_bytes):
    """按页返回文字；顺序沿用 PDF 内容流，双栏页面不会左右混排。"""
    with _pdfium_lock:
        pdf = pypdfium2.PdfDocument(file_bytes)
        try:
            pages = []
            for index in range(len(pdf)):
                page = pdf[index]
                textpage = page.get_textpage()
                pages.append(_clean(textpage.get_text_bounded()))
                textpage.close()
                page.close()
            return pages
        finally:
            pdf.close()


def _clean(text):
    # PDFium 用 \x02 表示行尾连字符；还原成原文的连字符和换行，不擅自合并单词。
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\x02\n", "-\n").replace("\x02", "-\n")
