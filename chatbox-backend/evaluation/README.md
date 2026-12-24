# PDF 问答测试：怎么运行、怎么看结果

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
| 前4个片段覆盖参考页的比例（Page recall@4） | 前 4 个文本块覆盖多少用于核对答案的原文页；以文件名和页码共同标识页面，同页多块不重复计分 |
| 前4个片段找齐全部参考页的题目比例（All evidence@4） | 前 4 个文本块是否覆盖该题全部用于核对答案的原文页，适合跨页和跨文档题 |
| 参考页靠前程度（MRR@4） | 看第一个参考页排在第几位：第1位得1，第2位得0.5，没找到得0；最后按题取平均。它不检查答案内容 |
| 答案包含预期词句 | 把答案与事先写下的要点词句比较；每组要点至少出现一种写法才算通过。只是词句匹配，不代表事实正确 |
| 引用页的两种检查 | 一项看“引用的页里有多少是参考页”，另一项看“参考页里有多少被引用”。两项都不检查每句话的意思是否正确 |
| 文档没答案时正确拒答 | 文档里没答案时，系统是否说明找不到。请求报错不能算成功拒答 |
| 文档有答案却拒答 | 文档有答案，系统却说找不到的题目比例。因为答案格式检查没通过而拒答，也算在内 |
| 中间一题 / 95%的题不超过的耗时 | 中位数可理解为按耗时排序后中间一题；p95 表示约95%的题不超过这个时间。少量题的一次结果不能证明速度优势 |
| 模型调用和文本用量 | 记录模型实际报告的输入、输出 token 和调用次数；没有返回用量时就记为未知，不用字数冒充 |

找页分数只统计文档里有答案的题，JSON 会写明每项计入了多少题。请求报错另算，不放进正常分数平均值。代码把没有来源的回答当作拒答，目前没有把“模型认为没答案”和“输出格式没通过检查”分开统计。正确的同义表达可能被词句匹配漏掉，答错但碰巧出现关键词的内容也可能得分，所以仍要对照原文检查。

未计算美元费用：价格和缓存计费可能变化，未返回 usage 的失败尝试也可能收费，token 记录不能作为账单。

## LLM judge

短语匹配会漏掉同义说法，也会放过碰巧含关键词的错误答案。`evaluation.judge` 读取已保存的问答报告，对照原文页评三项：正确性、完整性、忠实度。它不重新运行问答；拒答题按规则判定，不调用模型。

```bash
python -m evaluation.judge --report evaluation/real/reports/guardrails/qa.json
```

默认使用 DeepSeek，与生成答案的模型相同，报告会标明不独立。换用其他兼容 OpenAI 接口的模型时，在 `.env` 设置 `JUDGE_MODEL`、`JUDGE_API_KEY` 和 `JUDGE_BASE_URL`。题目、答案和原文片段会发给该服务。

judge 需要先和人工比对，分数才有说服力：

```bash
# 1. 导出不含任何分数的标注表，由人填写三项标签
python -m evaluation.judge --report evaluation/real/reports/guardrails/qa.json --export-labels labels.json
# 2. 计算一致率和 Cohen's kappa
python -m evaluation.judge --report evaluation/real/reports/guardrails/qa.json --labels labels.json
```

如果标注几乎都是“正确”，kappa 会无法计算或不稳定。建议也标注最初版本的 `real/reports/qa.json`，那里有真实的错误答案。judge 在那份报告里找出了 t10 的错误数字，以及短语匹配误判为通过的 g09。

## 攻击评测

```bash
python -m evaluation.attacks.run                   # 约 40 秒，会调用 DeepSeek
python -m evaluation.attacks.run --without-filter  # 关闭规则过滤作对照
```

[16 个用例](attacks/cases.json)使用自编的恶意 PDF，走完整的入库和问答流程。“挡住攻击”和“仍能正确回答”分开统计，因为全部拒答也能挡住攻击，却没有用处。个人信息用例会检查实际发给模型的内容。通过只说明这些写法没有成功，不代表已经解决注入问题。

## 检索策略

`vector` 是只按意思找的原始方法；`hybrid` 在相同会话与文档范围内，分别按意思和关键词查找，再合并两个结果的排名，取前 4 个片段。这样不用直接相加两种含义不同的分数。

两路检索都执行范围过滤。关键词查找目前每次都要读取选定文档，还没有验证文档很多时的速度。通过 `.env` 中的 `RETRIEVAL_STRATEGY` 切换，默认为 `hybrid`。

在原始基线中，混合检索的预期词句命中比例为 77.8%，向量检索为 69.4%，但仍存在引用合法而数字错误、切块丢失完整句子等问题。结果属于自建开发集单次观察，不是事实准确率或无幻觉保证，详见复核记录。

## 回归测试

```bash
python -m pytest tests -q
```

测试覆盖原始 PDF 加载、文件指纹、页码映射、指标边界、异常与拒答区分、排名融合、会话范围和模型用量。用于读取器边界测试的内存空白页不构成评测语料，也不用于计算质量成绩。
