# AskMyDocs evaluation report

Mode: `qa`. Generated: 2026-12-23T20:06:32.036285+00:00.


The law is a fixed historical text, not legal advice or a claim about current law. Reference-page mismatches may need manual review when other passages also support an answer.
Offline ingestion can exceed public upload byte/chunk limits; those differences are recorded in metadata.
This uses original PDFs with author-created reference questions; it is not an independently reviewed held-out benchmark.

- Retrieval mode uses annotated standalone questions for follow-ups; it does not evaluate the question-rewrite model.
- QA mode uses the real rewrite and answer chains. Phrase match is a lexical proxy, not factual correctness.
- Citation metrics compare reference pages, not claim entailment. Unanswerable cases have no retrieval recall target.
- Errors are reported separately and never count as successful refusals. Null means not measured/not applicable.
- Runs are sequential with no repeated trials. Small latency differences should not be treated as statistically significant.

## Overall results

| Strategy | Cases / errors | Page recall@4 | All evidence@4 | MRR@4 | Median seconds | p95 seconds |
| --- | --- | --- | --- | --- | --- | --- |
| vector | 40 / 0 | 0.861 | 0.833 | 0.759 | 0.8227 | 1.2697 |
| hybrid | 40 / 0 | 0.889 | 0.861 | 0.817 | 0.7635 | 1.3677 |

| Strategy | Reference phrase match | Citation page precision | Citation page recall | Correct refusal | False refusal | Input / output tokens |
| --- | --- | --- | --- | --- | --- | --- |
| vector | 0.694 | 0.867 | 0.736 | 1.000 | 0.167 | 41039 / 2346 |
| hybrid | 0.778 | 0.922 | 0.819 | 1.000 | 0.111 | 42580 / 2329 |

Provider-reported usage is recorded per case in JSON, including whether all completed calls returned usage. Failed attempts may incur unreported tokens. Token counts exclude embeddings and are not an invoice.

## Results by category

| Strategy | Category | Cases | Page recall@4 | All evidence@4 |
| --- | --- | --- | --- | --- |
| vector | chinese_query | 2 | 0.000 | 0.000 |
| vector | direct | 23 | 0.913 | 0.913 |
| vector | follow_up | 2 | 1.000 | 1.000 |
| vector | multi_page | 4 | 0.750 | 0.500 |
| vector | table | 5 | 1.000 | 1.000 |
| vector | unanswerable | 4 | N/A | N/A |
| hybrid | chinese_query | 2 | 0.500 | 0.500 |
| hybrid | direct | 23 | 0.913 | 0.913 |
| hybrid | follow_up | 2 | 1.000 | 1.000 |
| hybrid | multi_page | 4 | 0.750 | 0.500 |
| hybrid | table | 5 | 1.000 | 1.000 |
| hybrid | unanswerable | 4 | N/A | N/A |

## Retrieval failures and errors

- `hybrid/t02`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p7, wind-federated-forecasting.pdf p4, wind-federated-forecasting.pdf p4, wind-federated-forecasting.pdf p14.
- `vector/t06`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p17, wind-federated-forecasting.pdf p6, wind-federated-forecasting.pdf p13, wind-federated-forecasting.pdf p11.
- `hybrid/t06`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p17, wind-federated-forecasting.pdf p6, wind-federated-forecasting.pdf p15, wind-federated-forecasting.pdf p17.
- `vector/t09`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p18, wind-federated-forecasting.pdf p12, wind-federated-forecasting.pdf p12, wind-federated-forecasting.pdf p9.
- `vector/t15`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p7, wind-federated-forecasting.pdf p12, wind-federated-forecasting.pdf p7, wind-federated-forecasting.pdf p8.
- `hybrid/t15`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p7, wind-federated-forecasting.pdf p7, wind-federated-forecasting.pdf p8, wind-federated-forecasting.pdf p7.
- `vector/t16`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p2, wind-federated-forecasting.pdf p16, wind-federated-forecasting.pdf p4, wind-federated-forecasting.pdf p19.
- `hybrid/t16`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p16, wind-federated-forecasting.pdf p4, wind-federated-forecasting.pdf p2, wind-federated-forecasting.pdf p13.
- `vector/z01`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p17, wind-federated-forecasting.pdf p18, wind-federated-forecasting.pdf p9, wind-federated-forecasting.pdf p6.
- `vector/z02`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p17, gdpr-data-subject-rights-excerpt-en.pdf p4, wind-federated-forecasting.pdf p18, gdpr-data-subject-rights-excerpt-en.pdf p1.
- `hybrid/z02`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p17, gdpr-data-subject-rights-excerpt-en.pdf p1, gdpr-data-subject-rights-excerpt-en.pdf p5, wind-federated-forecasting.pdf p18.

### Relevant evidence not ranked first

- `hybrid/t01`: first relevant page reciprocal rank = 0.250. See JSON for ranked passages.
- `vector/t02`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `vector/t10`: first relevant page reciprocal rank = 0.250. See JSON for ranked passages.
- `hybrid/t10`: first relevant page reciprocal rank = 0.333. See JSON for ranked passages.
- `vector/t12`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `vector/t16`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `hybrid/g05`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `vector/g07`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `vector/g08`: first relevant page reciprocal rank = 0.333. See JSON for ranked passages.
- `vector/g09`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `hybrid/g09`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `vector/g11`: first relevant page reciprocal rank = 0.250. See JSON for ranked passages.
- `hybrid/g11`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `hybrid/z01`: first relevant page reciprocal rank = 0.333. See JSON for ranked passages.

## Reproduction metadata

```json
{
  "git_revision": "2f43eceb1f0309eaa0a2ecad0fec45b1e2830319",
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
  "dataset_split": "real_document_development_only",
  "reference_review": "Author-created reference annotations for the original thesis and a fixed 9-page GDPR excerpt. Not independently reviewed; page matches are diagnostic, not legal or scientific validation.",
  "dataset_kind": "real_pdf",
  "documents": [
    {
      "filename": "wind-federated-forecasting.pdf",
      "sha256": "21fd509dd59bd81d63614ae697efab651417553ab9ecdc43447e8006ecec61a3",
      "bytes": 37798775,
      "pages": 19,
      "chunks": 82,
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
      "chunks": 45,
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
    "langchain_runner/chains.py": "83de5bbc4d3dc3d67cfe344d92a85b14ba8e7309cd3322ccdc7c6a5181b5c359",
    "langchain_runner/prompts.py": "7fa6519ebef3581360aded6c564cc87260c37bf1afdb92ae6521d429c17a552e",
    "langchain_runner/qa.py": "20862acb2060957a56d6f743f4d7cf982afe4758e879d38eac8cc38b09b635f6",
    "langchain_runner/retrieval.py": "b4ded54dbd797c705296fcfd0b8405b12feed15714f672adf0fb4e028186a586",
    "langchain_runner/summarize.py": "e5a00372a0310eeaa7100628f8fb71fa6f9b26b6354eea76f39aff192ec73ed9",
    "langchain_runner/usage.py": "2af23e53f9e5bf74cc449460b82ea10dffad837d79b98382d59f86efabd298e9",
    "langchain_runner/vectorstore.py": "7a090d00a889b6a4d06ed449ee90e57581b59ff4638eb3931bc2874eb45b188f",
    "evaluation/__init__.py": "bb1345fccb0336c81543906dda90d08be9f6eec8306069bc42d86f9661a15587",
    "evaluation/fixtures.py": "88b98835f1f30a2e6a49d79f045eb6cc0e864479475faf04ef22b74ba38091a8",
    "evaluation/metrics.py": "44de269baecdfa7fddd6a01a1d4546d63dfcf306e5564ab9363c8df963dfcba7",
    "evaluation/run.py": "1c7dba827188299c458198de16aa1e9742a8a5af59a0670db1f1e7dfa20651dc"
  },
  "setup_seconds": 3.2392568746581674,
  "timing": "warm index; excludes setup, includes Python retrieval overhead; sequential single trial"
}
```
