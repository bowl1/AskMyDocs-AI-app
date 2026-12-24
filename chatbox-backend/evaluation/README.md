# RAG 质量评测

当前评测仅使用仓库保留的两份真实 PDF：[19 页论文与 9 页 GDPR 节选](real/README.md)。旧合成业务语料、对应题集、生成器及基线报告已删除，不再作为评测依据。

- [PDF 文件](real/documents/)、[来源与页码映射](real/corpus.json)、[40 道测试题](real/cases.json)
- [检索报告](real/reports/retrieval.md)、[真实问答报告](real/reports/qa.md)、[逐题复核](real/reports/review.md)（原始基线）
- [改进总结：问题、改法与结果](real/reports/review-summary.md)
- [第二版改进结果](real/README.md#最新结果第二版改进)、[逐题复核](real/reports/improved-v2/review.md)
- 指纹、页数与参考页码在加载时检查；文件缺失或内容变更会停止评测。

## 运行

在项目根目录激活后端虚拟环境，再进入后端目录：

```bash
source chatbox-backend/.venv/bin/activate
cd chatbox-backend

# 默认使用 evaluation/real，检索评测不发送 LLM 请求。
HF_HOME="$PWD/hf_cache" python -m evaluation.run --mode retrieval \
  --output evaluation/real/reports/improved-v2/retrieval

# 配置 DEEPSEEK_API_KEY 后，先运行一道题验证提供商可用性。
HF_HOME="$PWD/hf_cache" python -m evaluation.run \
  --mode qa --case-ids t01 \
  --output evaluation/real/reports/improved-v2/qa-smoke

# 真实问答会向 DeepSeek 发送检索片段并消耗额度；指定输出，避免覆盖原基线。
HF_HOME="$PWD/hf_cache" python -m evaluation.run --mode qa \
  --output evaluation/real/reports/improved-v2/qa
```

可显式使用 `--dataset-dir evaluation/real`。两种模式默认只运行 `hybrid`，复现基线对比时加 `--strategies vector hybrid`。不指定 `--output` 时，结果写入所选数据集的 `reports/<mode>.json` 与 `.md`。`evaluation.fixtures` 仅加载/复制已有 PDF，不再从虚构业务文本生成文件。

首次加载 embedding 模型可能需要联网。已有缓存时可设置 `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1`。使用项目虚拟环境避免全局 Torch/Transformers 依赖冲突。

评测使用独立临时向量库，退出后删除索引，仓库 PDF 保留。入库与预热耗时不计入单题延迟，不衡量 HTTP 上传延迟。论文约 36 MB，仍超过公开 API 的 10 MB 限制；独立评测从本地入库，未放宽公开限制。

检索模式使用标注的独立问题替代追问，只评测检索器；真实问答模式使用原始追问并调用改写链。

## 指标含义

| 指标 | 定义与边界 |
| --- | --- |
| Page recall@4 | 前 4 个文本块覆盖多少参考证据页；以文件名和页码共同标识页面，同页多块不重复计分 |
| All evidence@4 | 前 4 个文本块是否覆盖该题全部参考证据页，适合跨页和跨文档题 |
| MRR@4 | 首个相关证据的排名倒数；只反映第一份相关证据的位置 |
| Reference phrase match | 是否包含每组参考短语的至少一种写法，是可解释的字面代理，不是答案正确率 |
| Citation page precision / recall | 返回来源页与参考证据页的匹配情况，不校验每个论断是否被原文支持 |
| Correct refusal | 对不可回答问题是否返回无来源的拒答；异常不算成功拒答 |
| False refusal | 可回答问题被拒答的比例；核验格式失败导致的拒答也计入 |
| Median / p95 latency | 单次预热后运行的实际耗时；小样本单次运行不足以证明统计显著差异 |
| Model usage | 提供商返回的 input/output token、已完成调用数和 usage 完整性，不用字符数估算 |

不可回答题不参与检索召回指标。报告 JSON 为每个指标记录样本数；异常单列计数，不进入质量均值。无来源回答按当前应用契约视为拒答，尚未细分“模型主动拒答”和“格式校验拒答”。短语匹配可能漏掉正确的同义表达，也可能被包含关键词的错误答案通过，必须结合人工审阅。

未计算美元费用：价格和缓存计费可能变化，未返回 usage 的失败尝试也可能收费，token 记录不能作为账单。

## 检索策略

`vector` 保留向量检索基线；`hybrid` 在相同会话与文档范围内，融合向量候选和 BM25 候选，再通过 RRF 返回前 4 个文本块。融合使用排名，不直接相加不可比的距离和词法分数。

两路检索都执行范围过滤。BM25 当前按查询读取文档，不代表已验证大规模性能。通过 `.env` 中的 `RETRIEVAL_STRATEGY` 切换，默认为 `hybrid`。

在原始基线中，混合检索的参考短语匹配为 77.8%，向量检索为 69.4%，但仍存在引用合法而数字错误、切块丢失完整句子等问题。结果属于自建开发集单次观察，不是事实准确率或无幻觉保证，详见复核记录。

## 回归测试

```bash
python -m pytest tests -q
```

测试覆盖原始 PDF 加载、文件指纹、页码映射、指标边界、异常与拒答区分、排名融合、会话范围和模型用量。用于读取器边界测试的内存空白页不构成评测语料，也不用于计算质量成绩。
