# AskMyDocs

一个可查看原文依据的 PDF 问答作品集项目。上传文档后，可以连续追问、查看回答引用的页码和文字，也可以总结选中的文档。

项目重点是把“找原文—回答—检查依据—评测—交付”做成可以检查和复现的完整流程。模型仍可能误判，当前实现不能保证所有答案正确。

[两分钟静音演示](docs/portfolio/demo.webm) · [演示讲稿](docs/portfolio/demo-script.md) · [架构说明](docs/architecture.md) · [运行与备份](docs/operations.md) · [真实 PDF 评测](chatbox-backend/evaluation/real/README.md)

演示视频明确标记为已有真实评测答案的交互回放，展示上传、提问、引用查看、历史恢复和停止操作。它不代表实际模型响应速度。

![点击引用查看原文（已有评测答案回放）](docs/portfolio/answer-with-source.png)

## 已实现

- React + TypeScript 界面，FastAPI 后端，DeepSeek 生成与核对答案。
- 用本地 `intfloat/e5-small-v2` 生成向量，Chroma 保存文字和向量，SQLite 保存匿名会话与配额。
- 结合向量与 BM25 关键词检索；扩展同页相邻文字，缺少信息时最多补查一轮。
- 按事实核对答案：模型判断支持关系，代码检查引用 ID、原文摘录和数字是否出现。通过后才逐条发给浏览器；点击引用能看到原文。
- 回答与摘要有进度提示和停止按钮；上传显示实际传输进度，随后显示读取与索引状态。
- 多文档选择、去重、删除；浏览器保存最近对话；有现成 GDPR 样例和问题。
- 锁定依赖、CI、Docker 持久化卷、健康检查，以及备份恢复和上线失败回滚脚本。

## 本地运行

需要 Python 3.11、Node.js 22.12 以上、uv 0.14.0，以及 DeepSeek API 密钥。第一次安装及第一次上传需要联网下载依赖和 embedding 模型。

```bash
cp .env.example .env
# 编辑 .env，填入 DEEPSEEK_API_KEY
uv sync --project chatbox-backend --frozen --python 3.11
npm ci
npm ci --prefix chatbox-frontend
bash run_local.sh
```

也可以运行 `docker compose up --build -d`，打开 http://localhost:4173 。Docker 使用同源 `/api/` 代理，保留数据与模型缓存，重建容器不会删除它们。旧版目录数据需要先备份再迁移，见[操作说明](docs/operations.md)。密钥始终保留在后端。

打开应用后点击 **Try sample PDF**，再点击 **Try a sample question** 即可开始。两个评测 PDF 都保留在[仓库目录](chatbox-backend/evaluation/real/documents/)：论文 19 页，GDPR 节选 9 页。论文大于网页的 10 MB 上传限制，仅供离线评测读取。

## 评测结果怎么看

保留 40 道真实文档题：36 道有答案，4 道应拒答。[改进版运行记录](chatbox-backend/evaluation/real/reports/improved-v2/qa.md)中，35/36 道命中预设答案短语，两次复跑均为 34/36；4 道应拒答题均拒答。详细问题和剩余缺陷见[复核说明](chatbox-backend/evaluation/real/reports/improved-v2/review.md)。

这不是独立人工审核的答案准确率。短语出现不代表整句事实、单位和条件都正确；检索得分也只说明有没有找到参考原文。题目用于开发，仍需要更大的独立测试集与人工复核。

最新一轮：正文提取由 pypdf 改为 PDFium，解决了单词被拆开的问题，并重跑了问答评测：[三次运行](chatbox-backend/evaluation/real/reports/pdfium-extraction/qa.md)均命中 35/36，4 道应拒答题均拒答；唯一未命中的是 t15（第 9.2 节的内容没有找到）。首轮检索略有下降：找全参考页由 30/36 变为 29/36，MRR@4 由 0.81 变为 0.76。

### LLM judge 与攻击评测

- [LLM judge](chatbox-backend/evaluation/README.md#llm-judge) 对照原文页，给已保存的答案评正确性、完整性和忠实度。加入防护后的 40 题中，短语命中仍为 35/36，judge 评为正确 40/40、完整 35/36（t15 仍缺一半）。目前 judge 与生成答案用的是同一模型，也还没有和人工标注比对，分数只作参考。
- [攻击评测](chatbox-backend/evaluation/attacks/reports/guarded.md) 共 16 例，包括恶意 PDF、攻击性提问、伪造历史、个人信息和正常对照，单次运行全部通过。[关闭规则过滤](chatbox-backend/evaluation/attacks/reports/without-filter.md)后同样全部通过，所以这组题还不能证明规则过滤带来了额外效果。

## 检查代码

```bash
uv run --project chatbox-backend --frozen pytest -c chatbox-backend/pyproject.toml chatbox-backend/tests -q
npm run lint --prefix chatbox-frontend
npm run build --prefix chatbox-frontend
cd chatbox-frontend
npx playwright install chromium
npm run test:e2e
```

后端隔离测试覆盖核对规则、补查、会话、上传限制、摘要覆盖、SSE、并发与取消；不调用付费模型。浏览器测试重放已有真实评测答案，检查上传流程、引用、历史、停止和错误提示，也不作为新的质量分数。CI 还会构建前后端镜像。完整交付验收记录见 [delivery-check.md](docs/delivery-check.md)。

## 主要边界

- 匿名会话 24 小时过期；每会话 5 份 PDF，每份最多 10 MB / 100 页 / 400 块，共 30 次上传、问答或摘要操作。失败或取消也可能消耗额度。
- 停止会中断浏览器连接，并阻止后续步骤；已经发给服务商的调用仍可能完成和计费。SSE 操作最多运行 300 秒；同一会话最多一个，服务最多四个。后端目前只支持单个 worker 的协调方式。
- 摘要会读取选中的全部正文块，上限 80 块；最终保留约 8 到 10 条要点，每条都带引用并核对过原文，未通过的会删去，所以不会列出所有细节。扫描件不做 OCR，复杂表格仍可能解析不完整。
- 浏览器历史不是账号记忆。文档和向量按会话隔离，原始上传 PDF 不长期保存。过期数据在创建新会话时清理，没有定时清理服务。
- 检索片段和最近对话会发送到 DeepSeek。邮箱、电话、银行卡、IBAN 和部分证件号会先换成占位符，返回后在本机还原；姓名、地址等没有固定格式的信息不会被替换。
- 防注入由规则过滤、提示词隔离和逐条核对共同完成，换个说法仍可能绕过。核对只说明“PDF 里这么写”，不能判断 PDF 本身是否属实；多份文档说法冲突时会要求模型分别列出。
- 有害内容审核针对用户问题和生成的说法，由 DeepSeek 判断；文档片段在发送前没有做有害内容审核。
- 引用、摘录和数字检查不能证明语义、单位或计算关系正确；生成与核对使用同一模型服务，可能有共同盲点。

## 代码入口

| 目录 | 内容 |
| --- | --- |
| `chatbox-backend/main.py` | API、会话与配额 |
| `chatbox-backend/langchain_runner/` | 检索、问答、核对与摘要 |
| `chatbox-backend/streaming.py` | SSE 传输、并发名额与取消 |
| `chatbox-backend/evaluation/` | 原始 PDF、参考题和实验报告 |
| `chatbox-frontend/src/` | 上传、回答、引用与历史界面 |
| `chatbox-frontend/e2e/` | 浏览器测试与演示录制 |
| `scripts/` | 备份、恢复与部署 |
| `docs/` | 架构、操作手册、验收和展示材料 |
