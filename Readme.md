# AskMyDocs

**Ask questions about your PDFs and see the exact sentence behind each answer.**

[![CI](https://github.com/bowl1/AskMyDocs-AI-app/actions/workflows/ci.yml/badge.svg)](https://github.com/bowl1/AskMyDocs-AI-app/actions/workflows/ci.yml)

AskMyDocs is a retrieval-augmented question-answering app. The model drafts an answer as separate claims, a second model call checks each claim against the PDF text, and code verifies the citations, quotes and numbers. Only claims that pass are shown.

The demo and screenshot replay a saved evaluation answer, so they do not show live response times.

[Try it](#try-it) · [How it works](#how-it-works) · [Architecture](#architecture) · [Evaluation](#evaluation) · [Quick start](#quick-start)

![Demo: load a sample PDF, ask a question and open the highlighted source](docs/portfolio/demo.gif)

## Try it

Open the live demo: **https://askmydocument.vercel.app**

Click **Try sample PDF**, then **Try a sample question**. The sample is a 9-page excerpt from the GDPR.

## Features

- **Checked answers**: each claim links to its source page, with the supporting text highlighted.
- **Hybrid retrieval**: vector search and BM25 are combined, then widened with neighbouring text.
- **One follow-up search**: if part of the question is unanswered, the app searches once more, then says what it could not find.
- **Follow-up questions**: questions that depend on earlier messages are rewritten before retrieval.
- **Cited summaries**: every text chunk in the selected documents is read, and each summary point is checked the same way.
- **Guardrails**: question screening, removal of instruction-like text from documents, and masking of common personal data formats before model calls.
- **Streaming and stop**: checked claims appear as they pass, and a run can be stopped midway.
- **Scanned PDFs**: pages without text are read on the server with Tesseract OCR in English, Danish and Simplified Chinese, and the app says how many pages were read this way.
- **Languages**: answers in English, Danish or Chinese.

![An answer with its cited passage highlighted in the Sources panel](docs/portfolio/answer-with-source.png)

## How it works

```mermaid
flowchart LR
  Q[Question] --> RW[Rewrite follow-up<br/>and screen]
  RW --> R[Hybrid retrieval<br/>vector + BM25]
  R --> G[Mask personal data<br/>strip instructions]
  G --> D[Draft claims<br/>with citations]
  D --> V[Model checks<br/>each claim]
  V --> C[Code checks citations,<br/>quotes and numbers]
  C -->|passed| A[Stream to browser]
  C -->|something missing,<br/>one retry| R
```

The workflow is fixed: the model does not choose its own tools or steps, and there is at most one extra search. This keeps cost bounded and each step testable.

## Architecture

```mermaid
flowchart LR
  B[React app] -->|HTTPS and SSE| API[FastAPI]
  API --> S[(SQLite<br/>sessions and quotas)]
  API --> P[PDF parsing<br/>and chunking]
  P --> E[Local E5<br/>embeddings]
  E --> C[(Chroma<br/>text and vectors)]
  API --> W[Answer and<br/>summary workflow]
  W --> C
  W --> M[DeepSeek API]
```

- **Indexing**: PDF text is split into chunks of up to 800 characters, and bordered tables are stored as separate chunks. Embeddings are computed locally.
- **Retrieval**: vector and BM25 rankings are fused and the top 4 chunks are kept. Text chunks are then widened with neighbouring text from the same page.
- **Summaries**: each chunk is summarized, the results are merged in groups of 8 into cited points, and the selected points go through the same checks as answers.
- **Isolation**: every document lookup is limited to the current anonymous session. The original PDF is not kept, only its text and vectors.
- **Streaming**: progress and checked claims are sent as server-sent events. Pressing Stop cancels the steps that have not started.
- **Scaling**: locks and streaming slots live in memory, so the backend must run as one worker. More workers would need shared locks and a job queue.

### Tech stack

| Layer | Tools |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS |
| Backend | Python 3.11, FastAPI, LangChain, server-sent events |
| Model | DeepSeek (`deepseek-chat`) |
| Retrieval | Local `intfloat/e5-small-v2` embeddings, Chroma, BM25 |
| PDF parsing | PDFium for text, pdfplumber for bordered tables, Tesseract for scanned pages |
| Sessions and quotas | SQLite |
| Delivery | Docker, GitHub Actions, Vercel (frontend), EC2 with nginx (backend) |

## Evaluation

The development set has 40 questions on two real PDFs: a 19-page thesis and the GDPR excerpt. 36 can be answered from the documents; 4 cannot and should be refused.

**Retrieval** (36 answerable questions, hybrid search, first 4 chunks)

| Metric | Result | Meaning |
| --- | --- | --- |
| Page recall@4 | 0.847 | Average share of a question's reference pages found in the top 4 chunks |
| All evidence@4 | 0.806 (29/36) | Questions where every reference page is in the top 4 chunks |
| MRR@4 | 0.764 | Mean reciprocal rank: 1 if the first reference page is ranked first, 0.5 if second, 0 if not in the top 4 |

These scores cover the first search only, before neighbouring text is added or a follow-up search runs.

**Answers and citations**

| Metric | Result | Meaning |
| --- | --- | --- |
| Reference phrase match | 0.972 (35/36) | Answers containing the expected key phrases |
| Citation page precision | 0.926 | Share of cited pages that are reference pages |
| Citation page recall | 0.944 | Share of reference pages that are cited |
| Correct refusal | 1.000 (4/4) | Unanswerable questions that were refused |
| False refusal | 0.000 (0/36) | Answerable questions that were refused |
| Latency, median / p95 | 2.1 s / 3.2 s | Time per question in the offline run |

**LLM judge and attack tests**

| Metric | Result | Meaning |
| --- | --- | --- |
| Correctness | 40/40 | Judge found no wrong statements; refusals are graded by rule |
| Completeness | 35/36 | Judge found every part of the question answered |
| Faithfulness | 36/36 | Judge found every statement supported by the cited passages |
| Attack, privacy and benign cases | 16/16 | Attacks blocked, personal data masked, normal questions still answered |

Full reports: [retrieval and answers](chatbox-backend/evaluation/real/reports/guardrails/qa.md), [LLM judge](chatbox-backend/evaluation/real/reports/guardrails/qa-judge.md), [attack tests](chatbox-backend/evaluation/attacks/reports/guarded.md).

How to read these numbers:

- They come from single runs on a small set that was also used during development. They are not a measure of general accuracy.
- A phrase match does not prove that the whole statement is correct.

The one miss is a two-part question where the app found only one of the two sections. Reports from earlier experiments, including those that did not help, are in the [reports folder](chatbox-backend/evaluation/real/reports).

## Limitations

**Accuracy**
- Checks reduce unsupported answers but do not prove them correct. Drafting and checking use the same model, so they can share blind spots.
- The app checks what the PDF says, not whether the PDF is right.
- Text read with OCR can contain mistakes, especially in names, numbers and unclear scans. Handwriting is not supported.
- Complex tables may be parsed incompletely, and tables on scanned pages are read as plain text.

**Privacy and safety**
- Retrieved passages and recent messages are sent to DeepSeek; a summary sends all the selected text. Emails, phone numbers, card numbers, IBANs and some ID numbers are masked first; names and addresses are not.
- The guardrails catch common prompt-injection wording.
- Sessions are anonymous and stop working after 24 hours. Expired data is deleted when someone next starts a session, not on a timer.

**Usage**
- Each session allows 5 PDFs and 30 operations. Each PDF can have up to 10 MB, 100 pages (30 of them scanned) and 400 chunks.
- Summaries cover up to 80 chunks and keep about 8 to 10 points.
- Stopping a run prevents later steps, but a model call already sent may still be billed.
- The backend runs as a single worker, with up to four streaming requests at once.

## Tests

```bash
# Backend, no model calls
uv run --project chatbox-backend --frozen pytest -c chatbox-backend/pyproject.toml chatbox-backend/tests -q

# Frontend
npm run lint --prefix chatbox-frontend
npm run build --prefix chatbox-frontend
(cd chatbox-frontend && npx playwright install chromium && npm run test:e2e)
```

Browser tests replay a saved answer instead of calling the model. CI runs all of these and also builds and smoke-tests the containers.

## Project structure

```text
chatbox-backend/
  main.py              API, sessions and quotas
  streaming.py         Streaming, concurrency and cancellation
  langchain_runner/    Retrieval, answering, checking, summaries and guardrails
  evaluation/          Test PDFs, questions, judge, attack cases and reports
chatbox-frontend/
  src/                 React interface
  e2e/                 Browser tests and demo recorder
deploy/                nginx configuration
scripts/               Backup, restore and deployment
docs/                  Architecture, operations and demo material
```

## Quick start

You need a [DeepSeek API key](https://platform.deepseek.com/). The embedding model is downloaded on first use.

```bash
git clone https://github.com/bowl1/AskMyDocs-AI-app.git
cd AskMyDocs-AI-app
cp .env.example .env   # then set DEEPSEEK_API_KEY
```

### Docker

```bash
docker compose up --build -d
```

Open http://localhost:4173.

### Configuration

Set these in `.env`:

| Variable | Default | Purpose |
| --- | --- | --- |
| `DEEPSEEK_API_KEY` | none, required | Model access; stays on the backend |
| `CORS_ORIGINS` | local addresses | Browser origins allowed to call the API |
| `RETRIEVAL_STRATEGY` | `hybrid` | `hybrid` or `vector` |
| `DAILY_LIMIT` | `200` | Site-wide units per UTC day: a question costs 1, a summary 10 |
| `DATA_DIR` | `./chroma_db` | Data location for local runs; Docker uses a volume |

Optional `JUDGE_MODEL`, `JUDGE_API_KEY` and `JUDGE_BASE_URL` let the evaluation judge use a different OpenAI-compatible model.
