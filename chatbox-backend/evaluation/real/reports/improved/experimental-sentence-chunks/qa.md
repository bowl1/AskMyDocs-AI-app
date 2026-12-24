# 问答系统测试记录

读表提示：`hybrid` 是“按意思找＋按关键词找”，`vector` 只按意思找。比例列的 1.000 表示 100%；“参考页靠前程度”越接近 1，说明越早看到相关页面。括号中的题数是该项实际计入的题目数。找页和引用分数都不能代替事实检查。

这是一轮中间实验的记录，不代表目前默认使用的做法。实验为何被替换，见[改进总结](../../review-summary.md)。

找页分数只看第一次查找。如果后来补查才找到答案，这里的找页分数不会上升；回答是否完整，还要结合答案表和逐题记录来看。

测试内容：实际调用模型问答（`qa`）。记录时间：2026-12-23T20:30:59.219667+00:00。


法规使用固定的旧版本，仅用于文档问答测试，不是现行法律咨询。有时另一页也能证明答案，和参考页不同不一定就是答错，需要查看原文。
这里直接读取本地 PDF，因此可以测试超过网页上传大小限制的论文；页数和片段数限制仍保留。具体文件信息在文末。
测试用的是实际 PDF，问题和参考答案由本项目整理，没有请独立人员复核。这套题也参与了调试，不能用分数推断新文档上的表现。

- `retrieval` 只检查能否找到原文。追问题使用事先补全的问题，因此这项成绩不能证明系统能正确理解聊天历史。
- `qa` 实际调用模型回答，也会处理聊天历史。自动评分只看答案有没有预期的词句，仍可能把答非所问的内容算对。
- 引用评分只比较页码，不检查每句话是否真的由原文支持。文档没有答案的题不计入找页成绩。
- 请求报错单独统计，不算“正确地拒绝回答”。`N/A` 或 `null` 表示没有可用成绩或不适用，不是零分。
- 这份报告只记录一次依次运行的结果。少量耗时差异可能来自波动，不能据此认定某种方法一定更快。

## 总体结果

| 检索方法 | 题数 / 请求报错数 | 前4个片段覆盖参考页的比例 | 前4个片段找齐全部参考页的题目比例 | 参考页靠前程度 | 中间一题的耗时（秒） | 95%的题不超过的耗时（秒） |
| --- | --- | --- | --- | --- | --- | --- |
| vector | 40 / 0 | 0.708 | 0.667 | 0.616 | 1.6989 | 2.3936 |
| hybrid | 40 / 0 | 0.875 | 0.833 | 0.748 | 1.8041 | 2.6911 |

| 检索方法 | 答案包含预期词句的比例 | 所引页面中属于参考页的比例 | 参考页中被答案引用的比例 | 无答案题正确拒答的比例 | 有答案题却拒答的比例 | 输入 / 输出 token |
| --- | --- | --- | --- | --- | --- | --- |
| vector | 0.750 | 0.750 | 0.625 | 1.000 | 0.167 | 147996 / 7918 |
| hybrid | 0.778 | 0.911 | 0.750 | 1.000 | 0.167 | 153860 / 8081 |

同名 JSON 保存每题的模型用量。token 是模型计算文本长度的单位，不等于字数；这里不含把 PDF 转成检索向量的开销，也不能当作账单。失败请求还可能有未记录的用量。

## 按题目类型看结果

| 检索方法 | 题目类型 | 题数 | 前4个片段覆盖参考页的比例 | 前4个片段找齐全部参考页的题目比例 |
| --- | --- | --- | --- | --- |
| vector | 中文提问 | 2 | 0.000 | 0.000 |
| vector | 直接问答 | 23 | 0.739 | 0.739 |
| vector | 需要理解上文的追问 | 2 | 1.000 | 1.000 |
| vector | 需要多个页面 | 4 | 0.625 | 0.250 |
| vector | 查表格 | 5 | 0.800 | 0.800 |
| vector | 文档里没有答案 | 4 | N/A | N/A |
| hybrid | 中文提问 | 2 | 0.000 | 0.000 |
| hybrid | 直接问答 | 23 | 0.957 | 0.957 |
| hybrid | 需要理解上文的追问 | 2 | 1.000 | 1.000 |
| hybrid | 需要多个页面 | 4 | 0.625 | 0.250 |
| hybrid | 查表格 | 5 | 1.000 | 1.000 |
| hybrid | 文档里没有答案 | 4 | N/A | N/A |

## 第一次查找没有找齐参考页，或请求出错的题

- `vector/t02`: 第一次查找没有找齐参考页；实际找到的页： wind-federated-forecasting.pdf 第7页, wind-federated-forecasting.pdf 第14页, wind-federated-forecasting.pdf 第14页, wind-federated-forecasting.pdf 第14页.
- `hybrid/t02`: 第一次查找没有找齐参考页；实际找到的页： wind-federated-forecasting.pdf 第7页, wind-federated-forecasting.pdf 第14页, wind-federated-forecasting.pdf 第4页, wind-federated-forecasting.pdf 第5页.
- `vector/t06`: 第一次查找没有找齐参考页；实际找到的页： wind-federated-forecasting.pdf 第6页, wind-federated-forecasting.pdf 第17页, wind-federated-forecasting.pdf 第15页, wind-federated-forecasting.pdf 第12页.
- `vector/t09`: 第一次查找没有找齐参考页；实际找到的页： wind-federated-forecasting.pdf 第18页, wind-federated-forecasting.pdf 第12页, wind-federated-forecasting.pdf 第9页, wind-federated-forecasting.pdf 第12页.
- `vector/t10`: 第一次查找没有找齐参考页；实际找到的页： wind-federated-forecasting.pdf 第6页, wind-federated-forecasting.pdf 第6页, wind-federated-forecasting.pdf 第9页, wind-federated-forecasting.pdf 第9页.
- `vector/t11`: 第一次查找没有找齐参考页；实际找到的页： wind-federated-forecasting.pdf 第14页, wind-federated-forecasting.pdf 第14页, wind-federated-forecasting.pdf 第2页, wind-federated-forecasting.pdf 第19页.
- `vector/t15`: 第一次查找没有找齐参考页；实际找到的页： gdpr-data-subject-rights-excerpt-en.pdf 第6页, wind-federated-forecasting.pdf 第7页, wind-federated-forecasting.pdf 第7页, wind-federated-forecasting.pdf 第12页.
- `hybrid/t15`: 第一次查找没有找齐参考页；实际找到的页： wind-federated-forecasting.pdf 第7页, wind-federated-forecasting.pdf 第7页, gdpr-data-subject-rights-excerpt-en.pdf 第8页, wind-federated-forecasting.pdf 第8页.
- `vector/t16`: 第一次查找没有找齐参考页；实际找到的页： wind-federated-forecasting.pdf 第16页, wind-federated-forecasting.pdf 第2页, wind-federated-forecasting.pdf 第5页, wind-federated-forecasting.pdf 第19页.
- `hybrid/t16`: 第一次查找没有找齐参考页；实际找到的页： wind-federated-forecasting.pdf 第16页, wind-federated-forecasting.pdf 第2页, wind-federated-forecasting.pdf 第7页, wind-federated-forecasting.pdf 第13页.
- `vector/g06`: 第一次查找没有找齐参考页；实际找到的页： gdpr-data-subject-rights-excerpt-en.pdf 第2页, gdpr-data-subject-rights-excerpt-en.pdf 第1页, gdpr-data-subject-rights-excerpt-en.pdf 第8页, gdpr-data-subject-rights-excerpt-en.pdf 第3页.
- `vector/g08`: 第一次查找没有找齐参考页；实际找到的页： gdpr-data-subject-rights-excerpt-en.pdf 第6页, gdpr-data-subject-rights-excerpt-en.pdf 第6页, gdpr-data-subject-rights-excerpt-en.pdf 第7页, gdpr-data-subject-rights-excerpt-en.pdf 第7页.
- `vector/g15`: 第一次查找没有找齐参考页；实际找到的页： gdpr-data-subject-rights-excerpt-en.pdf 第5页, gdpr-data-subject-rights-excerpt-en.pdf 第2页, gdpr-data-subject-rights-excerpt-en.pdf 第2页, gdpr-data-subject-rights-excerpt-en.pdf 第6页.
- `hybrid/g15`: 第一次查找没有找齐参考页；实际找到的页： gdpr-data-subject-rights-excerpt-en.pdf 第4页, gdpr-data-subject-rights-excerpt-en.pdf 第8页, gdpr-data-subject-rights-excerpt-en.pdf 第1页, gdpr-data-subject-rights-excerpt-en.pdf 第3页.
- `vector/z01`: 第一次查找没有找齐参考页；实际找到的页： wind-federated-forecasting.pdf 第18页, wind-federated-forecasting.pdf 第19页, wind-federated-forecasting.pdf 第18页, wind-federated-forecasting.pdf 第17页.
- `hybrid/z01`: 第一次查找没有找齐参考页；实际找到的页： wind-federated-forecasting.pdf 第18页, wind-federated-forecasting.pdf 第18页, wind-federated-forecasting.pdf 第12页, wind-federated-forecasting.pdf 第17页.
- `vector/z02`: 第一次查找没有找齐参考页；实际找到的页： wind-federated-forecasting.pdf 第18页, wind-federated-forecasting.pdf 第17页, gdpr-data-subject-rights-excerpt-en.pdf 第4页, gdpr-data-subject-rights-excerpt-en.pdf 第7页.
- `hybrid/z02`: 第一次查找没有找齐参考页；实际找到的页： wind-federated-forecasting.pdf 第17页, wind-federated-forecasting.pdf 第18页, wind-federated-forecasting.pdf 第19页, gdpr-data-subject-rights-excerpt-en.pdf 第5页.

### 找到了参考页，但没有排在最前面的题

- `hybrid/t01`: 首个参考页的位置得分为 0.250。 完整的片段顺序见同名 JSON。
- `hybrid/t06`: 首个参考页的位置得分为 0.333。 完整的片段顺序见同名 JSON。
- `vector/t07`: 首个参考页的位置得分为 0.500。 完整的片段顺序见同名 JSON。
- `vector/t08`: 首个参考页的位置得分为 0.250。 完整的片段顺序见同名 JSON。
- `hybrid/t09`: 首个参考页的位置得分为 0.333。 完整的片段顺序见同名 JSON。
- `hybrid/t10`: 首个参考页的位置得分为 0.333。 完整的片段顺序见同名 JSON。
- `hybrid/t11`: 首个参考页的位置得分为 0.500。 完整的片段顺序见同名 JSON。
- `vector/t13`: 首个参考页的位置得分为 0.333。 完整的片段顺序见同名 JSON。
- `vector/t15`: 首个参考页的位置得分为 0.500。 完整的片段顺序见同名 JSON。
- `vector/g05`: 首个参考页的位置得分为 0.250。 完整的片段顺序见同名 JSON。
- `hybrid/g05`: 首个参考页的位置得分为 0.333。 完整的片段顺序见同名 JSON。
- `hybrid/g06`: 首个参考页的位置得分为 0.333。 完整的片段顺序见同名 JSON。
- `vector/g07`: 首个参考页的位置得分为 0.333。 完整的片段顺序见同名 JSON。
- `vector/g09`: 首个参考页的位置得分为 0.500。 完整的片段顺序见同名 JSON。
- `hybrid/g09`: 首个参考页的位置得分为 0.500。 完整的片段顺序见同名 JSON。
- `hybrid/g11`: 首个参考页的位置得分为 0.500。 完整的片段顺序见同名 JSON。
- `vector/g15`: 首个参考页的位置得分为 0.500。 完整的片段顺序见同名 JSON。
- `hybrid/h02`: 首个参考页的位置得分为 0.500。 完整的片段顺序见同名 JSON。

## 本次运行使用的文件和设置

```json
{
  "git_revision": "289c0f5b47871d01e5673a0e75e3c3c1c1a3540f",
  "python": "3.10.5",
  "packages": {
    "chromadb": "1.4.0",
    "langchain-community": "0.4.1",
    "langchain-huggingface": "1.2.0",
    "sentence-transformers": "5.2.0",
    "pypdf": "6.5.0"
  },
  "embedding_model": "intfloat/e5-small-v2",
  "model": "deepseek-chat",
  "k": 4,
  "hybrid_candidate_k": 20,
  "rrf_constant": 60,
  "pipeline": {
    "chunking": "sentences-v2",
    "context_neighbor_radius": 1,
    "max_evidence_chars": 18000,
    "verification": "independent claims, exact quotes and number presence"
  },
  "dataset_split": "real_document_development_only",
  "reference_review": "Author-created reference annotations for the original thesis and a fixed 9-page GDPR excerpt. Not independently reviewed; page matches are diagnostic, not legal or scientific validation.",
  "dataset_kind": "real_pdf",
  "documents": [
    {
      "filename": "wind-federated-forecasting.pdf",
      "sha256": "21fd509dd59bd81d63614ae697efab651417553ab9ecdc43447e8006ecec61a3",
      "bytes": 37798775,
      "pages": 19,
      "chunks": 64,
      "evaluation_chunk_limit": 400,
      "page_map": null,
      "exceeds_public_upload_bytes": true,
      "exceeds_public_chunk_limit": false,
      "source_url": null
    },
    {
      "filename": "gdpr-data-subject-rights-excerpt-en.pdf",
      "sha256": "89505562895d18018f376bdfeb7896c81abd7644d3ae3454d79b53539eb89172",
      "bytes": 434851,
      "pages": 9,
      "chunks": 36,
      "evaluation_chunk_limit": 400,
      "page_map": [
        {
          "pdf_page": 1,
          "original_pdf_page": 39,
          "printed_page": "L 119/39"
        },
        {
          "pdf_page": 2,
          "original_pdf_page": 40,
          "printed_page": "L 119/40"
        },
        {
          "pdf_page": 3,
          "original_pdf_page": 41,
          "printed_page": "L 119/41"
        },
        {
          "pdf_page": 4,
          "original_pdf_page": 42,
          "printed_page": "L 119/42"
        },
        {
          "pdf_page": 5,
          "original_pdf_page": 43,
          "printed_page": "L 119/43"
        },
        {
          "pdf_page": 6,
          "original_pdf_page": 44,
          "printed_page": "L 119/44"
        },
        {
          "pdf_page": 7,
          "original_pdf_page": 45,
          "printed_page": "L 119/45"
        },
        {
          "pdf_page": 8,
          "original_pdf_page": 46,
          "printed_page": "L 119/46"
        },
        {
          "pdf_page": 9,
          "original_pdf_page": 47,
          "printed_page": "L 119/47"
        }
      ],
      "exceeds_public_upload_bytes": false,
      "exceeds_public_chunk_limit": false,
      "source_url": "https://www.legislation.gov.uk/eur/2016/679/pdfs/eur_20160679_adopted_en.pdf"
    }
  ],
  "dataset_sha256": {
    "corpus.json": "b85a21f24133e03c098c325b3b910f49c85bc507376281340d4a475eddd5035b",
    "cases.json": "9ad6172e199fe5ffaadff833ac021a2fba0abede3a3076eab479fd14192b80bc"
  },
  "source_sha256": {
    "langchain_runner/__init__.py": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "langchain_runner/chains.py": "1689fcc47c7cf3339b2c020ad243623347057ac1538ef373a4b88942fae6ce4b",
    "langchain_runner/chunking.py": "7f68af3f9071c19a0a0ea0544ec6f78195dd789a09795f72d8fdd5b8cac1ffee",
    "langchain_runner/grounding.py": "6f34227d6b6182e1668742addfe11ba71c9b3d25f9f57651583c98433d910043",
    "langchain_runner/prompts.py": "741417536085b60c9619f9fab650d9a4ad589a6f2e5cd73f6d77c3c794d46709",
    "langchain_runner/qa.py": "adf0c20e75ec179b99218edb189f6271c9f9e82c1d5866f07d8c1bb49a861807",
    "langchain_runner/retrieval.py": "b4ded54dbd797c705296fcfd0b8405b12feed15714f672adf0fb4e028186a586",
    "langchain_runner/summarize.py": "e5a00372a0310eeaa7100628f8fb71fa6f9b26b6354eea76f39aff192ec73ed9",
    "langchain_runner/usage.py": "2af23e53f9e5bf74cc449460b82ea10dffad837d79b98382d59f86efabd298e9",
    "langchain_runner/vectorstore.py": "bd6893a48ae02c4295644b62e1291b61f49238385e8ff3d4d89e6a3a59b7fd94",
    "evaluation/__init__.py": "bb1345fccb0336c81543906dda90d08be9f6eec8306069bc42d86f9661a15587",
    "evaluation/compare.py": "10b2aec23d5de19bd05ef0df9a057a05f93f189b3df6c3c6cdf01158b8a39667",
    "evaluation/fixtures.py": "76e239cbedf816d4a7628618584a895046c89f1f9f8bd106840a731135cefe19",
    "evaluation/metrics.py": "6aa534f17e0e3d421673b6d7764c887344e43649fc736c5674050ba5b38cc40a",
    "evaluation/run.py": "ebdfff0016be7e8586cbf1d5fad66a664b0cd39a8248e01010e3c1fd67d4aa55"
  },
  "setup_seconds": 3.6261242916807532,
  "timing": "warm index; excludes setup, includes Python retrieval overhead; sequential single trial"
}
```
