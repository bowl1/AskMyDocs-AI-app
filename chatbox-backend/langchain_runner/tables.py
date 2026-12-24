"""按字符坐标读取带表题的横线表格和带边框的表格；识别不出时返回空，不影响正文入库。"""
import logging
import re
import unicodedata
from io import BytesIO

logger = logging.getLogger(__name__)
# 表题需要有分隔符和后续文字；正文中的 “Table 7 shows” 或句尾 “Table 12.” 不算。
CAPTION = re.compile(r"^(?:Table\s*\d+\s*[:.：]\s*\S|表\s*\d+)", re.IGNORECASE)
MAX_CAPTION_GAP = 40


def _center(word):
    return (word["top"] + word["bottom"]) / 2


def _lines(words, tolerance=2.5):
    # 上下标与同行文字的高度略有差异；与前一个字比较，脚注上标不会把一行拆开。
    lines, previous = [], None
    for word in sorted(words, key=_center):
        if lines and _center(word) - previous <= tolerance:
            lines[-1].append(word)
        else:
            lines.append([word])
        previous = _center(word)
    return [sorted(line, key=lambda item: item["x0"]) for line in lines]


def _cells(line, separate=True):
    """列间距明显大于词间距时分列，返回 (文本, 左, 右)；separate=False 时整行合为一格。"""
    cells, previous = [], None
    for word in line:
        gap = word["x0"] - previous["x1"] if previous else 0
        if previous is None or (separate and gap >= 0.75 * max(previous["size"], word["size"])):
            cells.append((word["text"], word["x0"], word["x1"]))
        else:
            joiner = " " if gap >= 1.2 else ""
            # 保留上标，避免把 10 的 7 次方读成 107。
            if not joiner and word["size"] < .85 * previous["size"] and word["bottom"] < previous["bottom"] - 1:
                joiner = "^"
            text, left, _ = cells[-1]
            cells[-1] = (text + joiner + word["text"], left, word["x1"])
        previous = word
    return [(unicodedata.normalize("NFKC", text), left, right) for text, left, right in cells]


def _align(cells, header):
    # 单元格数与表头不一致时按水平位置归列并留空，避免数值错位到别的列名下。
    if len(cells) == len(header):
        return [text for text, _, _ in cells]
    row = [""] * len(header)
    for text, left, right in cells:
        def distance(index):
            _, start, end = header[index]
            return max(start - right, left - end, 0), abs(start + end - left - right)
        index = min(range(len(header)), key=distance)
        row[index] = (row[index] + " " + text).strip()
    return row


def _rule_groups(page):
    # 同一张三线表的横线左右端点一致；并排的表端点不同，因此会自然分开。
    groups = {}
    for item in page.lines + page.rects:
        if item["height"] < 1.5 and item["x1"] - item["x0"] > 60:
            key = next((key for key in groups if abs(key[0] - item["x0"]) < 2 and abs(key[1] - item["x1"]) < 2),
                       (item["x0"], item["x1"]))
            groups.setdefault(key, []).append(item["top"])
    return {key: sorted(tops) for key, tops in groups.items()}


def _captions(lines):
    # 并排表题会在同一行，按每个 “Table N:” 起点切开；续行归入上方水平范围重叠的表题。
    captions = []
    for line in lines:
        starts = [i for i in range(len(line)) if CAPTION.match(" ".join(word["text"] for word in line[i:i + 3]))]
        # 单元格或正文中间出现的 “Table N.” 不是表题；并排表题前会有明显空隙。
        starts = [i for i in starts if i == 0 or line[i]["x0"] - line[i - 1]["x1"] > 2 * line[i]["size"]]
        for number, start in enumerate(starts):
            part = line[start:starts[number + 1] if number + 1 < len(starts) else None]
            captions.append({"lines": [part], "x0": part[0]["x0"], "x1": part[-1]["x1"],
                             "top": min(w["top"] for w in part), "bottom": max(w["bottom"] for w in part)})
    return captions


def _caption_text(caption, words, stop):
    # 表题可能折行；只收集表题与横线之间的文字。
    left, right = caption["x0"] - 5, caption["x1"] + 5
    extra = [w for w in words if caption["bottom"] - 1 < _center(w) < stop and w["x1"] > left and w["x0"] < right]
    return " ".join(_cells(line, separate=False)[0][0] for line in caption["lines"] + _lines(extra))


def _ruled_tables(page, words):
    tables, captions = [], _captions(_lines(words))
    for (left, right), tops in _rule_groups(page).items():
        near = sorted((c for c in captions if left <= (c["x0"] + c["x1"]) / 2 <= right), key=lambda c: c["top"])
        for index, caption in enumerate(near):
            start = near[index - 1]["bottom"] if index else 0
            end = near[index + 1]["top"] if index + 1 < len(near) else float("inf")
            above = [top for top in tops if start < top <= caption["top"] + 1]
            below = [top for top in tops if caption["bottom"] - 1 <= top < end]
            gap_above = caption["top"] - above[-1] if above else float("inf")
            gap_below = below[0] - caption["bottom"] if below else float("inf")
            # 表题可在表格上方或下方，取距离更近的一侧。
            rules, gap = (below, gap_below) if gap_below <= gap_above else (above, gap_above)
            if len(rules) < 3 or gap > MAX_CAPTION_GAP:
                continue
            inside = [w for w in words if left - 3 <= (w["x0"] + w["x1"]) / 2 <= right + 3]
            head = _lines([w for w in inside if rules[0] <= _center(w) <= rules[1]])
            body = _lines([w for w in inside if rules[1] < _center(w) <= rules[-1]])
            if not head or not body:
                continue
            columns = max((_cells(line) for line in head), key=len)
            if len(columns) < 2:
                continue
            titles = [_align(_cells(line), columns) for line in head]
            header = [" ".join(filter(None, parts)) for parts in zip(*titles)]
            tables.append({"caption": _caption_text(caption, words, rules[0] - 1 if rules is below else 0),
                           "header": header, "rows": [_align(_cells(line), columns) for line in body],
                           "bbox": (left, rules[0], right, rules[-1])})
    return tables


def _bordered_tables(page, taken):
    tables = []
    for table in page.find_tables():
        x0, top, x1, bottom = table.bbox
        if any(x0 < b[2] and x1 > b[0] and top < b[3] and bottom > b[1] for b in taken):
            continue
        rows = [[unicodedata.normalize("NFKC", " ".join((cell or "").split())) for cell in row]
                for row in table.extract(x_tolerance=1.5)]
        # 流程图和代码框也有边框；要求至少两行两列且大部分单元格有内容。
        filled = sum(bool(cell) for row in rows for cell in row)
        if len(rows) >= 2 and len(rows[0]) >= 2 and filled >= .6 * sum(map(len, rows)):
            tables.append({"caption": "Table", "header": rows[0], "rows": rows[1:], "bbox": table.bbox})
    return tables


def page_tables(page):
    words = page.extract_words(x_tolerance=1.5, extra_attrs=["size"])
    tables = _ruled_tables(page, words)
    return tables + _bordered_tables(page, [table["bbox"] for table in tables])


def table_chunks(table, limit=800):
    # 按行切分，每块都重复表题和表头，单独命中时仍知道每列含义。
    prefix = table["caption"] + "\n" + " | ".join(table["header"])
    chunks, current = [], prefix
    for row in table["rows"]:
        line = "\n" + " | ".join(row)
        if len(current) + len(line) > limit and current != prefix:
            chunks.append(current)
            current = prefix
        current += line
    return [*chunks, current]


def extract_tables(file_bytes):
    """返回 {页码: [文本块]}。表格是正文的补充，读取失败时记录日志并继续入库。"""
    result = {}
    try:
        import pdfplumber
        with pdfplumber.open(BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                try:
                    chunks = [chunk for table in page_tables(page) for chunk in table_chunks(table)]
                    if chunks:
                        result[page.page_number] = chunks
                except Exception:
                    logger.warning("Table extraction failed on page %s", page.page_number, exc_info=True)
                finally:
                    page.close()
    except Exception:
        logger.warning("Table extraction unavailable for this PDF", exc_info=True)
    return result
