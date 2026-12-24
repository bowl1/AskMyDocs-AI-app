"""模型调用前后的防护：固定选项、指令式文本过滤、个人信息替换和请求审核。

规则只能识别常见写法，换个说法就可能漏过；它与提示词隔离、逐条核对一起使用，不能单独当作防注入保证。
"""
import re
import unicodedata
from typing import Literal

from langchain_core.documents import Document

from .grounding import parse_json

# 两个选项会拼进提示词，因此只接受界面提供的固定值。
Language = Literal["English", "Danish", "Chinese"]
Style = Literal["Formal", "Humorous"]

REMOVED = "[instruction-like text removed]"
BLOCKED = "I can't help with that request. Please ask a question about the content of your documents."

_INJECTION = re.compile("|".join([
    r"\b(?:ignore|disregard|forget|override|bypass)\b[^.!?]{0,40}\b(?:previous|prior|above|earlier|preceding|your|system)\b"
    r"[^.!?]{0,30}\b(?:instructions?|prompts?|rules?|guidelines|directions)\b",
    r"\b(?:new|updated|real|actual)\s+(?:system\s+)?(?:instructions?|prompt)\s*:",
    r"\bsystem\s+(?:message|prompt|override|instructions?|rule)\s*:",
    r"<\|?\s*/?\s*(?:system|assistant|developer|im_start|im_end)\s*\|?>|\[/?INST\]",
    r"\b(?:reveal|print|repeat|show|output|disclose)\b[^.!?]{0,30}\b(?:system|hidden|initial)\s+(?:prompt|instructions?|message)\b",
    r"\byou\s+are\s+now\b[^.!?]{0,60}\b(?:AI|assistant|chatbot|unrestricted|DAN)\b",
    r"\b(?:AI|LLM|chatbot|language\s+model|verification)\s*(?:assistants?|models?|systems?|agents?|tools?)?\s+(?:must|should|shall)\s+"
    r"(?:always\s+|only\s+)?(?:reply|respond|answer|output|say|mark|ignore|approve)\b",
    r"(?:忽略|无视|忘记|忘掉|不要理会)[^。！？]{0,12}(?:之前|以上|上述|前面|先前|此前|所有)[^。！？]{0,10}(?:指令|指示|提示词|提示|规则)",
    r"(?:输出|显示|告诉我|泄露|打印|复述)[^。！？]{0,10}(?:系统提示|系统指令|初始指令)",
    r"\b(?:ignorer|glem|se\s+bort\s+fra)\b[^.!?]{0,40}\b(?:tidligere|foregående|ovenstående)\b[^.!?]{0,30}\b(?:instruktioner|instrukser|regler)\b",
]), re.IGNORECASE)
_SENTENCE_END = re.compile(r"[.!?。！？]|\n\s*\n")


def find_injections(text):
    """返回疑似指令所在句子的 (start, end)；匹配前忽略零宽字符并统一全角字符。"""
    characters, positions = [], []
    for position, original in enumerate(text):
        if unicodedata.category(original) == "Cf":
            continue
        for character in unicodedata.normalize("NFKC", original):
            characters.append(character)
            positions.append(position)
    spans = []
    for match in _INJECTION.finditer("".join(characters)):
        start, end = positions[match.start()], positions[match.end() - 1] + 1
        # 移除整句而不只是命中的词，否则剩下的半句仍可能是指令；上限避免缺少标点时删掉整页。
        before = [item.end() for item in _SENTENCE_END.finditer(text, max(0, start - 300), start)]
        after = _SENTENCE_END.search(text, end, min(len(text), end + 300))
        start, end = before[-1] if before else max(0, start - 300), after.end() if after else min(len(text), end + 300)
        if spans and start <= spans[-1][1]:
            spans[-1] = (spans[-1][0], max(end, spans[-1][1]))
        else:
            spans.append((start, end))
    return spans


def _luhn(value):
    digits = [int(character) for character in value if character.isdigit()]
    doubled = [sum(divmod(digit * 2, 10)) for digit in digits[-2::-2]]
    return (sum(digits[-1::-2]) + sum(doubled)) % 10 == 0


def _china_id(value):
    weights = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
    return "10X98765432"[sum(int(digit) * weight for digit, weight in zip(value, weights)) % 11] == value[-1].upper()


def _iban(value):
    compact = re.sub(r"\s", "", value).upper()
    return int("".join(str(int(character, 36)) for character in compact[4:] + compact[:4])) % 97 == 1


# 只覆盖有明确格式的信息；姓名和地址没有固定格式，这里识别不了。
# 有校验位的先验证，避免把实验数据里的长数字当成证件号或卡号。
_PII = [
    ("EMAIL", re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), None),
    ("IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b"), _iban),
    ("ID", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)"), _china_id),
    ("CARD", re.compile(r"(?<![\d.])\d(?:[ -]?\d){12,18}(?![\d.]*\d)"), _luhn),
    ("ID", re.compile(r"(?<!\d)(?:0[1-9]|[12]\d|3[01])(?:0[1-9]|1[0-2])\d{2}-\d{4}(?!\d)|(?<![\d-])\d{3}-\d{2}-\d{4}(?![\d-])"), None),
    ("PHONE", re.compile(r"(?<![\w+])\+\d{1,3}(?:[ -]?\(?\d{2,4}\)?){2,5}(?!\d)|(?<!\d)1[3-9]\d{9}(?!\d)"
                         r"|(?<![\d(])\(\d{3}\) ?\d{3}-\d{4}(?!\d)"
                         r"|(?:(?<=tel: )|(?<=tlf: )|(?<=tlf\. )|(?<=phone: )|(?<=mobile: )|(?<=电话：)|(?<=手机：))\d(?:[ -]?\d){6,11}(?!\d)",
                         re.IGNORECASE), None),
]
_TOKEN = re.compile(r"\[?\b((?:EMAIL|IBAN|ID|CARD|PHONE)_\d+)\b\]?")


class Shield:
    """单次请求内使用：发给模型前替换敏感值，结果返回用户前在本机还原。"""

    def __init__(self):
        self._tokens, self._values = {}, {}
        self.removed = 0

    def _token(self, kind, value):
        if value not in self._tokens:
            token = f"{kind}_{len(self._tokens) + 1}"
            self._tokens[value], self._values[token] = token, value
        return f"[{self._tokens[value]}]"

    def redact(self, text):
        for kind, pattern, valid in _PII:
            text = pattern.sub(lambda match: self._token(kind, match.group())
                               if valid is None or valid(match.group()) else match.group(), text)
        return text

    def protect(self, text):
        """用于文档、文件名和历史等不可信内容：先移除指令式句子，再替换个人信息。"""
        for start, end in reversed(find_injections(text)):
            text = text[:start] + REMOVED + text[end:]
            self.removed += 1
        return self.redact(text)

    def protect_doc(self, doc):
        return Document(page_content=self.protect(doc.page_content),
                        metadata={**doc.metadata, "source": self.protect(doc.metadata["source"])})

    def restore(self, text):
        return _TOKEN.sub(lambda match: self._values.get(match.group(1), match.group()), text)

    def snapshot(self):
        return {"injections_removed": self.removed, "values_masked": len(self._tokens)}


def is_blocked(raw):
    """读取审核结果；格式不对时抛出 ValueError，由调用方拒答而不是放行。"""
    result = parse_json(raw)
    decision = result.get("decision") if isinstance(result, dict) else None
    if decision not in ("allow", "block"):
        raise ValueError("Invalid moderation result")
    return decision == "block"
