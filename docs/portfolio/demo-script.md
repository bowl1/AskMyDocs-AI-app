# 两分钟作品集展示

[演示视频](demo.webm)约 2 分 15 秒，是静音浏览器录屏，明确标记为已有评测答案的交互回放。它使用真实 9 页 GDPR PDF，以及 `guardrails/qa.json` 中 g16 的答案和来源；上传入库接口用界面测试响应代替。它用于展示产品流程，不能展示真实模型延迟或代替线上验收。浏览器测试也使用这份回放，不增加质量评测题目或分数。

| 时间 | 画面 | 介绍重点 |
| --- | --- | --- |
| 0–12 秒 | 首页 | 上传 PDF、提问、查看原文；说明本片是回放 |
| 12–30 秒 | Try sample PDF | 仓库保留真实 PDF，区分上传与索引状态 |
| 30–57 秒 | 输入问题、回答 | 先检索，再生成并核对事实，通过后才显示 |
| 57–79 秒 | 点击引用 | 展示文件名、PDF 页码和支持片段 |
| 79–94 秒 | 刷新历史 | 历史只保存在当前浏览器，会话 24 小时过期 |
| 94–108 秒 | Stop | 停止后续步骤，已经发出的调用可能完成 |
| 108–120 秒 | 评测说明 | 讲清结果、开发集规模和局限 |

重新录制：先完成 `npm ci --prefix chatbox-frontend` 和 `npx playwright install chromium`（在前端目录执行），再运行 `cd chatbox-frontend && node e2e/record-demo.mjs`。输出覆盖本目录的视频和截图。直接录出的视频约 20 MB，提交前用完整版 ffmpeg 压缩到约 1 MB：`ffmpeg -i demo.webm -an -vf "fps=12,scale=1280:-2" -c:v libvpx-vp9 -b:v 0 -crf 32 demo-small.webm`，再替换原文件。README 开头的 `demo.gif` 由压缩后的视频剪出：`ffmpeg -i demo.webm -filter_complex "select='between(t,11.5,16)+between(t,30,34.5)+between(t,42.5,48.5)+between(t,57.5,66)',setpts=N/12/TB,fps=8,scale=1100:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse=dither=none:diff_mode=rectangle" -loop 0 demo.gif`；重录后时间点可能需要微调。录制不需要 API 密钥，没有音乐或语音。

现场演示可打开应用后点击 **Try sample PDF**，再点 **Try a sample question**。推荐问题：

- What are the rights to rectification, erasure and data portability, and how quickly must a controller respond to a request?
- What format does Article 20 require for data portability?
- What is the weather tomorrow?（展示文档之外的问题如何拒答）

论文 PDF 超过网页 10 MB 限制，仅在离线评测中读取；不要为演示绕过上传限制。GDPR 页码是 9 页节选的页码，原版页码映射见评测数据。

介绍技术贡献时可以这样说：

> 我做了一个带来源检查的 PDF 问答应用。它结合向量和关键词检索，针对缺失信息最多补查一次；模型生成事实后，还会检查引用、原文摘录和数字。为了展示改进是否有用，我保留了两份真实 PDF、40 道题和重复实验。交付部分补了流式进度、取消、自动检查、持久化部署及备份恢复。

讲评测时应说“36 道可回答题中，35 道命中预设答案短语，4 道应拒答题均拒答”，不要把它写成经过人工审核的答案准确率。生成和核对使用同一模型服务，可能有共同盲点；目前还缺独立人工复核和更大的独立测试集。
