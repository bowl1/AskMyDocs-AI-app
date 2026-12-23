"""可离线测试的 BM25 与倒数排名融合；不把两种检索分数直接相加。"""
import math
import re
from collections import Counter


def tokens(text):
    # 保留错误码、型号等标识符；中文使用单字和相邻双字，不新增分词服务依赖。
    result = re.findall(r"[a-z0-9]+(?:[-_][a-z0-9]+)*", text.lower())
    for run in re.findall(r"[\u4e00-\u9fff]+", text):
        result.extend(run)
        result.extend(run[i:i + 2] for i in range(len(run) - 1))
    return result


def identity(doc):
    # 新旧 Chroma 返回的 Document 不一定包含 ID，元数据可提供稳定的块身份。
    meta = doc.metadata
    return (meta.get("session_id"), meta["document_id"], meta["chunk_order"])


def bm25_rank(question, docs, limit=20):
    query = set(tokens(question))
    if not docs or not query:
        return []
    counts = [Counter(tokens(doc.page_content)) for doc in docs]
    lengths = [sum(count.values()) for count in counts]
    average = sum(lengths) / len(lengths) or 1
    frequency = Counter(term for count in counts for term in query if term in count)
    scores = []
    for index, count in enumerate(counts):
        score = 0.0
        for term in query:
            tf = count[term]
            if not tf:
                continue
            df = frequency[term]
            inverse = math.log(1 + (len(docs) - df + 0.5) / (df + 0.5))
            score += inverse * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * lengths[index] / average))
        if score > 0:
            scores.append((score, index))
    scores.sort(key=lambda item: (-item[0], item[1]))
    return [docs[index] for _, index in scores[:limit]]


def fuse_rankings(rankings, k=4, constant=60):
    scores, documents = {}, {}
    for ranking in rankings:
        seen = set()
        for rank, doc in enumerate(ranking, 1):
            key = identity(doc)
            if key in seen:
                continue
            seen.add(key)
            documents[key] = doc
            scores[key] = scores.get(key, 0) + 1 / (constant + rank)
    # 分数相同沿用首次出现的顺序，使结果可复现。
    keys = sorted(scores, key=lambda key: -scores[key])[:k]
    return [documents[key] for key in keys]
