# AskMyDocs evaluation report

Mode: `qa`. Generated: 2026-12-23T20:30:59.219667+00:00.


The law is a fixed historical text, not legal advice or a claim about current law. Reference-page mismatches may need manual review when other passages also support an answer.
Offline ingestion bypasses the public API byte limit, but keeps its page/chunk limits; differences are recorded in metadata.
This uses original PDFs with author-created reference questions; it is not an independently reviewed held-out benchmark.

- Retrieval mode uses annotated standalone questions for follow-ups; it does not evaluate the question-rewrite model.
- QA mode uses the real rewrite and answer chains. Phrase match is a lexical proxy, not factual correctness.
- Citation metrics compare reference pages, not claim entailment. Unanswerable cases have no retrieval recall target.
- Errors are reported separately and never count as successful refusals. Null means not measured/not applicable.
- Runs are sequential with no repeated trials. Small latency differences should not be treated as statistically significant.

## Overall results

| Strategy | Cases / errors | Page recall@4 | All evidence@4 | MRR@4 | Median seconds | p95 seconds |
| --- | --- | --- | --- | --- | --- | --- |
| vector | 40 / 0 | 0.708 | 0.667 | 0.616 | 1.6989 | 2.3936 |
| hybrid | 40 / 0 | 0.875 | 0.833 | 0.748 | 1.8041 | 2.6911 |

| Strategy | Reference phrase match | Citation page precision | Citation page recall | Correct refusal | False refusal | Input / output tokens |
| --- | --- | --- | --- | --- | --- | --- |
| vector | 0.750 | 0.750 | 0.625 | 1.000 | 0.167 | 147996 / 7918 |
| hybrid | 0.778 | 0.911 | 0.750 | 1.000 | 0.167 | 153860 / 8081 |

Provider-reported usage is recorded per case in JSON, including whether all completed calls returned usage. Failed attempts may incur unreported tokens. Token counts exclude embeddings and are not an invoice.

## Results by category

| Strategy | Category | Cases | Page recall@4 | All evidence@4 |
| --- | --- | --- | --- | --- |
| vector | chinese_query | 2 | 0.000 | 0.000 |
| vector | direct | 23 | 0.739 | 0.739 |
| vector | follow_up | 2 | 1.000 | 1.000 |
| vector | multi_page | 4 | 0.625 | 0.250 |
| vector | table | 5 | 0.800 | 0.800 |
| vector | unanswerable | 4 | N/A | N/A |
| hybrid | chinese_query | 2 | 0.000 | 0.000 |
| hybrid | direct | 23 | 0.957 | 0.957 |
| hybrid | follow_up | 2 | 1.000 | 1.000 |
| hybrid | multi_page | 4 | 0.625 | 0.250 |
| hybrid | table | 5 | 1.000 | 1.000 |
| hybrid | unanswerable | 4 | N/A | N/A |

## Retrieval failures and errors

- `vector/t02`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p7, wind-federated-forecasting.pdf p14, wind-federated-forecasting.pdf p14, wind-federated-forecasting.pdf p14.
- `hybrid/t02`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p7, wind-federated-forecasting.pdf p14, wind-federated-forecasting.pdf p4, wind-federated-forecasting.pdf p5.
- `vector/t06`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p6, wind-federated-forecasting.pdf p17, wind-federated-forecasting.pdf p15, wind-federated-forecasting.pdf p12.
- `vector/t09`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p18, wind-federated-forecasting.pdf p12, wind-federated-forecasting.pdf p9, wind-federated-forecasting.pdf p12.
- `vector/t10`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p6, wind-federated-forecasting.pdf p6, wind-federated-forecasting.pdf p9, wind-federated-forecasting.pdf p9.
- `vector/t11`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p14, wind-federated-forecasting.pdf p14, wind-federated-forecasting.pdf p2, wind-federated-forecasting.pdf p19.
- `vector/t15`: not all reference pages retrieved; retrieved: gdpr-data-subject-rights-excerpt-en.pdf p6, wind-federated-forecasting.pdf p7, wind-federated-forecasting.pdf p7, wind-federated-forecasting.pdf p12.
- `hybrid/t15`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p7, wind-federated-forecasting.pdf p7, gdpr-data-subject-rights-excerpt-en.pdf p8, wind-federated-forecasting.pdf p8.
- `vector/t16`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p16, wind-federated-forecasting.pdf p2, wind-federated-forecasting.pdf p5, wind-federated-forecasting.pdf p19.
- `hybrid/t16`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p16, wind-federated-forecasting.pdf p2, wind-federated-forecasting.pdf p7, wind-federated-forecasting.pdf p13.
- `vector/g06`: not all reference pages retrieved; retrieved: gdpr-data-subject-rights-excerpt-en.pdf p2, gdpr-data-subject-rights-excerpt-en.pdf p1, gdpr-data-subject-rights-excerpt-en.pdf p8, gdpr-data-subject-rights-excerpt-en.pdf p3.
- `vector/g08`: not all reference pages retrieved; retrieved: gdpr-data-subject-rights-excerpt-en.pdf p6, gdpr-data-subject-rights-excerpt-en.pdf p6, gdpr-data-subject-rights-excerpt-en.pdf p7, gdpr-data-subject-rights-excerpt-en.pdf p7.
- `vector/g15`: not all reference pages retrieved; retrieved: gdpr-data-subject-rights-excerpt-en.pdf p5, gdpr-data-subject-rights-excerpt-en.pdf p2, gdpr-data-subject-rights-excerpt-en.pdf p2, gdpr-data-subject-rights-excerpt-en.pdf p6.
- `hybrid/g15`: not all reference pages retrieved; retrieved: gdpr-data-subject-rights-excerpt-en.pdf p4, gdpr-data-subject-rights-excerpt-en.pdf p8, gdpr-data-subject-rights-excerpt-en.pdf p1, gdpr-data-subject-rights-excerpt-en.pdf p3.
- `vector/z01`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p18, wind-federated-forecasting.pdf p19, wind-federated-forecasting.pdf p18, wind-federated-forecasting.pdf p17.
- `hybrid/z01`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p18, wind-federated-forecasting.pdf p18, wind-federated-forecasting.pdf p12, wind-federated-forecasting.pdf p17.
- `vector/z02`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p18, wind-federated-forecasting.pdf p17, gdpr-data-subject-rights-excerpt-en.pdf p4, gdpr-data-subject-rights-excerpt-en.pdf p7.
- `hybrid/z02`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p17, wind-federated-forecasting.pdf p18, wind-federated-forecasting.pdf p19, gdpr-data-subject-rights-excerpt-en.pdf p5.

### Relevant evidence not ranked first

- `hybrid/t01`: first relevant page reciprocal rank = 0.250. See JSON for ranked passages.
- `hybrid/t06`: first relevant page reciprocal rank = 0.333. See JSON for ranked passages.
- `vector/t07`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `vector/t08`: first relevant page reciprocal rank = 0.250. See JSON for ranked passages.
- `hybrid/t09`: first relevant page reciprocal rank = 0.333. See JSON for ranked passages.
- `hybrid/t10`: first relevant page reciprocal rank = 0.333. See JSON for ranked passages.
- `hybrid/t11`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `vector/t13`: first relevant page reciprocal rank = 0.333. See JSON for ranked passages.
- `vector/t15`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `vector/g05`: first relevant page reciprocal rank = 0.250. See JSON for ranked passages.
- `hybrid/g05`: first relevant page reciprocal rank = 0.333. See JSON for ranked passages.
- `hybrid/g06`: first relevant page reciprocal rank = 0.333. See JSON for ranked passages.
- `vector/g07`: first relevant page reciprocal rank = 0.333. See JSON for ranked passages.
- `vector/g09`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `hybrid/g09`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `hybrid/g11`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `vector/g15`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `hybrid/h02`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.

## Reproduction metadata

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
