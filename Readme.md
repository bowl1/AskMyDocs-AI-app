# ✨ AskMyDocs - RAG Assistant

AskMyDocs is a portfolio RAG application for PDF question answering. Upload documents into an isolated anonymous session, ask follow-up questions, and inspect cited source passages. Answers use evidence IDs validated against retrieved chunks; this checks source membership, not factual entailment, and does not guarantee hallucination-free answers.

---

Live demo: https://askmydocument.vercel.app/

---

## 🚀 Features

- PDF upload and ingestion to Chroma (HuggingFace `intfloat/e5-small-v2` embeddings), with ruled and bordered tables stored as separate row/column passages
- Hybrid vector + BM25 retrieval, with at most one follow-up search when part of a question is unanswered
- Claim-based answers with evidence ID, support-quote and number checks, plus expandable source passages
- Full-coverage hierarchical summaries of selected documents (up to 80 text chunks)
- History-aware question rewriting, browser-persisted conversation history, tone/language controls
- Session-scoped multi-document listing, selection, deletion, and content-based deduplication
- One-click copy of responses
- Reproducible retrieval and QA evaluation with per-case reports

---

## ⚙️ Tech Stack

| Category        | Technology                            |
|-----------------|---------------------------------------|
| Frontend        | React + TypeScript + Vite             |
| Backend         | FastAPI, LangChain (LCEL)             |
| Model           | LLM Chat API                     |
| Embeddings      | HuggingFace `intfloat/e5-small-v2`    |
| Vector Store    | ChromaDB                              |
| Deployment      | Backend on AWS EC2 (Docker), Frontend on Vercel |

---

## Local development

Create a root `.env` using `.env.example`, then set `DEEPSEEK_API_KEY`.

```bash
python3 -m venv chatbox-backend/.venv
source chatbox-backend/.venv/bin/activate
pip install -r chatbox-backend/requirements.txt
npm ci --prefix chatbox-frontend
bash run_local.sh
```

Alternatively run `docker compose up --build`. Open http://localhost:4173. The first upload downloads the embedding model; internet access and model cache space are required. Set `VITE_API_URL` before building for a remotely hosted backend. It must be an address reachable from the user's browser.

Validation:

```bash
(cd chatbox-backend && python -m pytest tests -q)
npm run build --prefix chatbox-frontend
```

### Sessions, data, and demo limits

- A server-issued bearer token identifies an anonymous session. The browser stores it and conversation history in localStorage. Treat the token as private; sessions do not provide account recovery or synchronization across browsers.
- Sessions expire 24 hours after creation. Expired vectors are cleaned up when a new session is created; expiry denies access immediately, but deletion is not scheduled in the background.
- Limits: 5 PDFs per session, 10 MB / 100 pages / 400 chunks per PDF, 30 upload/question/summary operations per session. Failed operations may consume quota. New session creation is limited to 10 per source IP per hour. This is a demo safeguard, not distributed abuse protection; a shared reverse proxy may make clients share this limit.
- Select document checkboxes to narrow questions and summaries; selecting none searches all documents in this session. Changing scope or deleting a document clears the conversation. Clear history starts a new conversation while retaining uploaded documents.
- Summaries cover every selected text chunk, with hierarchical reduction. Selections above 80 chunks are rejected explicitly. Summaries are lossy and do not currently include verified citations.
- Scanned/image-only and encrypted PDFs are unsupported. No OCR is performed. PDF tables and complex layouts may lose structure.
- The backend stores extracted text and vectors, not original PDF files. Source passages can be expanded; opening an original PDF at its page is not implemented.
- Retrieved passages and conversation history are sent to DeepSeek. Avoid uploading confidential material to the public demo.
- Persistent data lives in `DATA_DIR` (default `./chroma_db`, relative to the backend working directory). Compose uses a host mount; the EC2 workflow uses the `chatbox-data` named volume. Existing legacy vectors without session metadata are excluded; re-upload old PDFs. Before replacing an existing deployment, back up any data stored only inside its old container.
- Configure `CORS_ORIGINS` for the actual frontend URL. Existing clients of `/delete_files` must switch to `DELETE /documents/{document_id}`. All document/QA endpoints require `X-Session-Token`, obtained via `POST /sessions`.

### Current verification scope

Automated tests cover citation rejection, history-aware retrieval inputs, session-scoped vector filters, unauthorized access, quota/expiry handling, upload bounds, deduplication, and full summary coverage. Model calls and vector storage are mocked in this suite; live model quality and end-to-end browser behavior require separate validation. The retained [real-document evaluation](chatbox-backend/evaluation/README.md) uses the original research paper and a 9-page GDPR excerpt with 40 reference questions. Its [live QA report](chatbox-backend/evaluation/real/reports/qa.md) and [review notes](chatbox-backend/evaluation/real/reports/review.md) distinguish lexical/citation metrics from factual correctness. The earlier synthetic corpus and reports have been removed.

---

## 🧭 Project Structure

```
.
├── chatbox-backend/          # Backend
│   ├── main.py               # FastAPI entrypoint
│   ├── langchain_runner/     # LangChain pipelines
│   │   ├── chains.py         # Chain assembly
│   │   ├── qa.py             # RAG QA flow
│   │   ├── summarize.py      # Library/document summaries
│   │   ├── prompts.py        # Prompt templates
│   │   └── vectorstore.py    # Chroma ingestion + retrieval
│   ├── tests/                # Backend tests
│   ├── startup.sh            # Container startup helper
│   ├── requirements.txt      # Python deps
│   └── dockerfile            # Backend container

├── chatbox-frontend/         # Frontend
│   ├── src/                  # React/Vite UI
│   │   ├── components/       # UI blocks
│   │   ├── lib/              # Client helpers (e.g., utils)
│   │   ├── assets/           # UI assets (not README screenshots)
│   │   ├── api.ts            # API client
│   │   └── App.tsx           # App shell
│   └── Dockerfile            # Frontend container
├── docker-compose.yml        # Local orchestration (frontend + backend with embedded Chroma)
├── run_local.sh              # Helper to launch locally
```

---


## 📂 Architecture Overview

### Backend (FastAPI + LangChain)
1) PDF ingest → split + embed → Chroma vector store  
2) Query → hybrid retriever → context assembly  
3) Claim generation → independent support check → server-side quote and number validation → one follow-up search if parts are missing
4) Answer with sources or refusal  
5) Full-coverage hierarchical summarization within demo limits

### Frontend (React/Vite)
1) Upload PDFs and trigger ingestion  
2) Chat UI for RAG QA with inline citations  
3) Conversation history, tone/language controls, copy-to-clipboard  
4) API calls to backend RAG endpoints


---

### Web UI

#### demo
![Demo GIF](./images/demo-web.gif)

#### Screenshots

#### 📄 User Case: 
<div style="display: flex; gap: 10px; flex-wrap: wrap;">
  <img src="images/web1.png" alt="Web UI 1">  
</div>

#### 📄 Summarize: 
<div style="display: flex; gap: 10px; flex-wrap: wrap;">
  <img src="images/web2.png" alt="Web UI 2">  
</div>

#### 📄 Question: 
<div style="display: flex; gap: 10px; flex-wrap: wrap;">
  <img src="images/web3.png" alt="Web UI 3" >    
</div>

#### ⚠️ No Matched Answer:
<div style="display: flex; gap: 10px; flex-wrap: wrap;">
  <img src="images/web4.png" alt="Web UI 4">  
</div>


---

### Mobile UI

#### demo

![Demo GIF](./images/demo-mobile.gif)

#### Screenshots

<div style="display: flex; gap: 10px; flex-wrap: wrap;">
  <img src="images/mobile1.png" alt="mobile UI 1" width="300">  
  <img src="images/mobile2.png" alt="mobile UI 2" width="300">  
</div>


## Real-document evaluation

The [real PDF dataset](chatbox-backend/evaluation/real/README.md) includes the original 19-page research paper and a 9-page GDPR rights excerpt, retained in the repository. It has separate questions, source fingerprints, original-page mappings, and reports. The paper exceeds the public API's 10 MB upload limit; offline evaluation reads it directly without changing that limit.
