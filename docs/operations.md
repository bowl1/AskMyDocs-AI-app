# 运行、备份和回滚

## 本地启动

需要 Python 3.11、Node.js 22.12 以上、uv 0.14.0。第一次安装和第一次上传需要联网下载依赖及 E5 模型。模型推理用 CPU，问答需要 DeepSeek API 密钥。

```bash
cp .env.example .env
# 编辑 .env，填入自己的 DEEPSEEK_API_KEY
uv sync --project chatbox-backend --frozen
npm ci
npm ci --prefix chatbox-frontend
bash run_local.sh
```

Docker 镜像已包含 OCR。本地直接运行时，识别扫描件需另装 Tesseract：macOS 用 `brew install tesseract tesseract-lang`，Debian/Ubuntu 用 `apt install tesseract-ocr tesseract-ocr-dan tesseract-ocr-chi-sim`；不装也能运行，只是扫描页会被跳过。

打开终端打印的前端地址。端口冲突时设置 `BACKEND_PORT=8001 bash run_local.sh`；脚本不会自行使用其他进程。退出脚本会关闭本次启动的前后端。若安装时已有其他 Python 版本的 `.venv`，建议用 `uv sync --project chatbox-backend --frozen --python 3.11` 重新同步。

`uv.lock` 锁定直接和间接依赖，`requirements.txt` 由同一锁文件导出并带哈希。更新依赖时先修改 `pyproject.toml`，再执行 `uv lock --project chatbox-backend` 和 `uv export --project chatbox-backend --frozen --no-dev --no-emit-project --output-file chatbox-backend/requirements.txt`，测试通过后一起提交。Linux 使用官方 PyTorch CPU 包。Node 依赖分别由根目录和前端的 `package-lock.json` 锁定。

## Docker 启动

```bash
docker compose up --build -d
curl --fail http://localhost:4173/api/ready
```

打开 http://localhost:4173 。Nginx 将 `/api/` 转发给后端，关闭 SSE 缓冲，浏览器走同源请求。后端只绑定宿主机 `127.0.0.1:8000`。`askmydocs_data` 保存 SQLite、文字和向量，`askmydocs_models` 保存下载的模型。`docker compose down` 保留这些卷；`down -v` 会删除它们，日常重启不使用后者。容器以普通用户运行，后端使用单个 worker。

若从旧版 Compose 的 `chatbox-backend/chroma_db` 目录升级，新卷不会自动导入旧数据。先停旧服务并备份，再把整个目录复制到新卷根目录，设置 UID/GID 为 10001:10001；不要只复制 SQLite 或只复制 Chroma。没有迁移需求时可直接使用新的空卷。旧 EC2 使用的 `chatbox-data` 卷仍由部署脚本沿用。

`GET /health` 仅说明进程能响应；`GET /ready` 额外检查 SQLite 能查询、密钥非空和剩余磁盘至少 50 MB，不会调用付费 API，也不能证明模型服务可用或模型已缓存。上线前还需手动完成一次样例上传、提问、引用查看和取消操作。公开部署应在入口配置 HTTPS，后台端口限制为受信代理可访问。反向代理可能让不同用户共享 IP 级创建配额。

## 备份与恢复

备份会短暂停止 Compose 后端，确保 SQLite 与 Chroma 不会边写边复制，然后恢复原来的运行状态。请先确认 `.env` 和当前 Compose 项目指向要备份的环境。

```bash
bash scripts/backup.sh
# 输出 backups/data-时间.tar.gz 和对应 .sha256
bash scripts/restore.sh backups/data-时间.tar.gz askmydocs-restore-演练时间
```

备份包含用户文字和会话访问凭证，请放在受限存储中；`backups/` 已被 Git 忽略。每次升级前备份，按使用频率安排定时备份，并保留至少一份异机副本。脚本本身不安装定时任务或上传云端。

恢复默认使用本地 `askmydocs-backend:latest` 镜像；其他标签可通过 `BACKEND_IMAGE=镜像名` 指定。恢复先核对 SHA-256，且只允许写入名称以 `askmydocs-restore-` 开头的新卷，不覆盖已有卷。恢复卷里是 `data/` 子目录。用同版本镜像启动临时实例，挂载新卷并设置 `DATA_DIR=/restore/data`，检查 `/ready`、旧会话和文档后，再在计划停机时把后端卷挂载改到这份数据。不要把备份压缩包直接覆盖正在运行的库。

## EC2 部署与回滚

CI 会运行后端隔离测试、前端检查和浏览器交互测试，并构建两个容器。模型质量评测需要真实 API 调用，不在普通 CI 中执行。

部署工作流改为手动触发，先重新运行前后端检查，再进入 `production` 环境。第一次使用需准备 `/opt/askmydocs` Git 仓库及 `/etc/askmydocs/backend.env`，该文件由管理员写入密钥和 `CORS_ORIGINS`，权限设为 600；不能提交到仓库。GitHub Secrets 只保存 `EC2_HOST`、`EC2_SSH_KEY`。可在 GitHub 给 `production` 配置环境审核人。

`backend.env` 至少包含：

```bash
DEEPSEEK_API_KEY=...
CORS_ORIGINS=https://askmydocument.vercel.app
DAILY_LIMIT=200
```

`DAILY_LIMIT` 是全站每个 UTC 日的付费额度：提问计 1 次，摘要计 10 次，上传不计。它限制的是次数，不是金额；携带很长历史的提问会更贵，因此 DeepSeek 账户仍应只保留小额余额。

外部请求只经过主机 nginx（配置见 `deploy/nginx-askmydocs.conf`）：它负责 HTTPS，并用访客的真实地址覆盖 `X-Forwarded-For`。容器只监听 `127.0.0.1:8000`，且只信任来自 Docker 网桥的转发头，所以每小时新建会话的限制按访客 IP 计算。部署脚本默认限制容器使用 700 MB 内存，超出部分最多使用 1000 MB 交换空间，可用 `DEPLOY_MEMORY` 和 `DEPLOY_MEMORY_SWAP` 调整。

Vercel 构建时由 `chatbox-frontend/vercel.json` 写入后端地址；更换服务器 IP 时，需要同时修改该文件和 nginx 配置，并重新签发证书。

构建使用提交 SHA 作为镜像标签。`scripts/deploy-backend.sh IMAGE ENV_FILE` 在构建成功后才替换旧容器，保留 `chatbox-backend:previous`，等待容器健康；失败时恢复旧镜像并重新检查。手动回滚也可以运行：

```bash
bash scripts/deploy-backend.sh chatbox-backend:previous /etc/askmydocs/backend.env
```

镜像回滚不撤销数据格式变化。升级前先备份，若新版本已经修改数据，恢复旧镜像可能还不够，需要按上面的新卷恢复流程处理。旧部署里的密钥从 GitHub 注入方式已移除，改用主机私有环境文件；准备好该文件后才能首次执行新的部署工作流。
