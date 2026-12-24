"""结构、原文摘录和数值校验；语义支持仍依赖独立模型判断，并非正确性证明。"""
import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation


def parse_json(raw):
    if raw.startswith("```json") and raw.endswith("```"):
        raw = raw[7:-3].strip()
    return json.loads(raw)


def normalized(text):
    return " ".join(unicodedata.normalize("NFKC", text).split())


def compact(text):
    # PDF 抽取常在单词内部插入空格；摘录比对忽略空白，但其余字符必须逐一相同。
    return "".join(normalized(text).split())


def locate_quote(quote, text):
    """返回摘录在原文中的逐字片段（含原有换行），供界面高亮；无法定位时返回 None。"""
    characters, positions = [], []
    for position, original in enumerate(text):
        for character in unicodedata.normalize("NFKC", original):
            if not character.isspace():
                characters.append(character)
                positions.append(position)
    target = compact(quote)
    start = "".join(characters).find(target) if target else -1
    return text[positions[start]:positions[start + len(target) - 1] + 1] if start >= 0 else None


# 条款、章节、图表编号是定位信息而非数值；复数形式允许 "Sections 3.2 and 9.2" 这类并列。
_LABEL = r"\d+(?:\.\d+)*(?:\(\w{1,3}\))*"
LOCATOR = re.compile(
    r"\b(?:articles|sections|tables|figures|paragraphs|chapters|algorithms|equations|points)\s+" + _LABEL +
    r"(?:\s*(?:,\s*(?:and|or)|,|and|or|to|[-–])\s*" + _LABEL + r")*"
    r"|\b(?:article|section|table|figure|fig\.|paragraph|chapter|algorithm|equation|eq\.|point|appendix)\s*" + _LABEL +
    r"|第\s*\d+(?:\.\d+)*\s*[条款节章项页]|[表图]\s*\d+(?:\.\d+)*|算法\s*\d+", re.IGNORECASE)


def locator_values(text):
    return numeric_values(" ".join(LOCATOR.findall(normalized(text))))


def numeric_values(text):
    values = set()
    # 1 month ↔ one month 不应仅因英文数字拼写不同而被拒绝；中文数字（如“一个月”）不在检查范围内。
    words = {word: str(number) for number, word in enumerate([
        "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
        "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"])}
    value_text = re.sub(r"\b(?:" + "|".join(words) + r")\b", lambda match: words[match.group().lower()],
                        normalized(text), flags=re.IGNORECASE)
    for match in re.finditer(r"(?<![A-Za-z0-9_.])[-+]?\d+(?:[.,]\d+)*(?:\s*(?:%|percent|per cent))?", value_text, re.IGNORECASE):
        token = match.group().strip()
        percentage = bool(re.search(r"%|percent|per cent", token, re.IGNORECASE))
        token = re.sub(r"\s*(?:%|percent|per cent)$", "", token, flags=re.IGNORECASE)
        if ',' in token and '.' not in token and token.count(',') == 1 and len(token.split(',')[1]) != 3:
            token = token.replace(',', '.')
        else:
            token = token.replace(',', '')
        try:
            value = Decimal(token)
            values.add(value / 100 if percentage else value)
        except InvalidOperation:
            continue
    return values


def parse_missing(raw, key):
    """读取尚未回答的部分；它只决定是否补查，格式不对时忽略，不影响已核验的事实。"""
    items = parse_json(raw).get(key)
    if not isinstance(items, list):
        return []
    result = []
    for item in items:
        if isinstance(item, dict) and all(isinstance(item.get(name), str) and item[name].strip() for name in ("part", "query")):
            result.append({name: " ".join(item[name].split())[:300] for name in ("part", "query")})
    return result[:2]


def parse_claims(raw, evidence):
    result = parse_json(raw)
    claims = result["claims"]
    if not isinstance(claims, list) or len(claims) > 8:
        raise ValueError("Invalid claims")
    for claim in claims:
        text, ids = claim["text"], claim["citation_ids"]
        if (not isinstance(text, str) or not text.strip() or len(text) > 1600 or
                re.search(r"\[C\d+\]", text) or not isinstance(ids, list) or not ids or
                any(not isinstance(key, str) or key not in evidence for key in ids)):
            raise ValueError("Invalid claim citation")
    return claims


def supported_claims(claims, raw, evidence, question=""):
    verdicts = parse_json(raw)["verdicts"]
    if not isinstance(verdicts, list) or len(verdicts) != len(claims):
        raise ValueError("Incomplete verification")
    indexed = {}
    for verdict in verdicts:
        index = verdict["claim_index"]
        if type(index) is not int or index not in range(len(claims)) or index in indexed:
            raise ValueError("Invalid verification index")
        if verdict["status"] not in {"supported", "contradicted", "insufficient", "harmful"}:
            raise ValueError("Invalid verification status")
        indexed[index] = verdict
    accepted, reasons = [], []
    for index, claim in enumerate(claims):
        verdict = indexed[index]
        if verdict["status"] != "supported":
            reasons.append({"claim_index": index, "reason": verdict["status"]})
            continue
        quotes = verdict.get("evidence", [])
        ids = set(claim["citation_ids"])
        valid = isinstance(quotes, list) and bool(quotes)
        covered = set()
        if valid:
            for item in quotes:
                key, quote = item.get("citation_id"), item.get("quote")
                if (not isinstance(key, str) or key not in ids or not isinstance(quote, str) or
                        len(compact(quote)) < 8 or compact(quote) not in compact(evidence[key].page_content)):
                    valid = False
                    break
                covered.add(key)
        if not valid or covered != ids:
            reasons.append({"claim_index": index, "reason": "invalid_support_quote"})
            continue
        # 数字必须能在所引证据中找到（含 70% ↔ 0.7 的等价形式），避免无依据地补数字。
        # 这只检查数值存在，不能证明该数字属于正确主体/时间或允许任意单位换算。
        available = numeric_values("\n".join(evidence[key].page_content for key in ids))
        # 编号可沿用用户问题中的写法（片段常不含自身的条款号或表号）；其余数值只认证据，问题里的数值不算依据。
        values = numeric_values(LOCATOR.sub(" ", normalized(claim["text"])))
        if not (values <= available and locator_values(claim["text"]) <= available | locator_values(question)):
            reasons.append({"claim_index": index, "reason": "unsupported_number"})
            continue
        located = [(item["citation_id"], locate_quote(item["quote"], evidence[item["citation_id"]].page_content)) for item in quotes]
        accepted.append({**claim, "quotes": [{"citation_id": key, "text": text} for key, text in located if text]})
    return accepted, reasons


def verification_payload(claims, evidence):
    # 同一证据只发送一次，避免多个论断重复携带长原文增加 token。
    cited = dict.fromkeys(key for claim in claims for key in claim["citation_ids"])
    return json.dumps({"claims": [{"claim_index": index, "text": claim["text"], "citation_ids": claim["citation_ids"]}
                                  for index, claim in enumerate(claims)],
                       "evidence": [{"citation_id": key, "text": evidence[key].page_content} for key in cited]}, ensure_ascii=False)


def claim_text(claim):
    return claim["text"].strip() + " " + "".join(f"[{key}]" for key in dict.fromkeys(claim["citation_ids"]))


def describe_source(key, doc, numbered_claims, restore):
    """生成界面所需的来源；claim 是论断在答案中的序号，界面据此只高亮支持所点论断的原文。"""
    return {"id": key, "document_id": doc.metadata["document_id"], "page": doc.metadata["page"],
            "source": restore(doc.metadata["source"]), "paragraph": doc.metadata.get("paragraph"), "text": restore(doc.page_content),
            "quotes": [{"claim": number, "text": restore(quote["text"])} for number, claim in numbered_claims
                       for quote in claim["quotes"] if quote["citation_id"] == key]}
