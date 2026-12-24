"""保留细粒度检索锚点，在生成时按完整句子边界扩展证据。"""
import re
from langchain_text_splitters import RecursiveCharacterTextSplitter

CHUNKING_VERSION = "anchors-800-tables-v2"
CONTEXT_VERSION = "sentence-windows-v2"
HARD_LIMIT = 800


def split_page(text):
    # 与原基线保持相同嵌入输入，避免扩大检索块后稀释匹配信号。
    return RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100).split_text(text)


def sentence_span(text, start, end, limit=4500):
    # 小数点后没有空白，不会把 0.45 当成句末；页末是可用证据的边界。
    boundaries = [0, *[match.end() for match in re.finditer(r"[.!?。！？](?:\s+|$)", text)], len(text)]
    left = max(boundary for boundary in boundaries if boundary <= start)
    right = min(boundary for boundary in boundaries if boundary >= end)
    if right - left <= limit:
        return left, right
    # 超长单句不无限扩展；仍保留完整检索块，由事实核验拒绝缺少的细节。
    return start, end
