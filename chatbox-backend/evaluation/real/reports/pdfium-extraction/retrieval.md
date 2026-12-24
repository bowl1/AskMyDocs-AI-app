# AskMyDocs evaluation report

Mode: `retrieval`. Generated: 2026-12-24T16:45:57.357543+00:00.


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
| hybrid | 40 / 0 | 0.847 | 0.806 | 0.764 | 0.0185 | 0.0411 |
| vector | 40 / 0 | 0.819 | 0.778 | 0.771 | 0.0102 | 0.0120 |

## Results by category

| Strategy | Category | Cases | Page recall@4 | All evidence@4 |
| --- | --- | --- | --- | --- |
| hybrid | chinese_query | 2 | 0.000 | 0.000 |
| hybrid | direct | 23 | 0.913 | 0.913 |
| hybrid | follow_up | 2 | 1.000 | 1.000 |
| hybrid | multi_page | 4 | 0.625 | 0.250 |
| hybrid | table | 5 | 1.000 | 1.000 |
| hybrid | unanswerable | 4 | N/A | N/A |
| vector | chinese_query | 2 | 0.000 | 0.000 |
| vector | direct | 23 | 0.870 | 0.870 |
| vector | follow_up | 2 | 1.000 | 1.000 |
| vector | multi_page | 4 | 0.625 | 0.250 |
| vector | table | 5 | 1.000 | 1.000 |
| vector | unanswerable | 4 | N/A | N/A |

## Retrieval failures and errors

- `hybrid/t02`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p7, wind-federated-forecasting.pdf p14, wind-federated-forecasting.pdf p4, wind-federated-forecasting.pdf p4.
- `hybrid/t06`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p17, wind-federated-forecasting.pdf p6, wind-federated-forecasting.pdf p17, wind-federated-forecasting.pdf p15.
- `vector/t06`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p6, wind-federated-forecasting.pdf p17, wind-federated-forecasting.pdf p13, wind-federated-forecasting.pdf p17.
- `vector/t09`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p12, wind-federated-forecasting.pdf p17, wind-federated-forecasting.pdf p12, wind-federated-forecasting.pdf p9.
- `hybrid/t15`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p7, wind-federated-forecasting.pdf p7, gdpr-data-subject-rights-excerpt-en.pdf p8, wind-federated-forecasting.pdf p8.
- `vector/t15`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p7, wind-federated-forecasting.pdf p7, wind-federated-forecasting.pdf p12, gdpr-data-subject-rights-excerpt-en.pdf p8.
- `hybrid/t16`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p16, wind-federated-forecasting.pdf p2, wind-federated-forecasting.pdf p4, wind-federated-forecasting.pdf p13.
- `vector/t16`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p2, wind-federated-forecasting.pdf p14, wind-federated-forecasting.pdf p16, wind-federated-forecasting.pdf p13.
- `vector/g06`: not all reference pages retrieved; retrieved: gdpr-data-subject-rights-excerpt-en.pdf p3, gdpr-data-subject-rights-excerpt-en.pdf p2, gdpr-data-subject-rights-excerpt-en.pdf p2, gdpr-data-subject-rights-excerpt-en.pdf p1.
- `hybrid/g15`: not all reference pages retrieved; retrieved: gdpr-data-subject-rights-excerpt-en.pdf p1, gdpr-data-subject-rights-excerpt-en.pdf p2, gdpr-data-subject-rights-excerpt-en.pdf p3, gdpr-data-subject-rights-excerpt-en.pdf p3.
- `vector/g16`: not all reference pages retrieved; retrieved: gdpr-data-subject-rights-excerpt-en.pdf p7, gdpr-data-subject-rights-excerpt-en.pdf p1, gdpr-data-subject-rights-excerpt-en.pdf p7, gdpr-data-subject-rights-excerpt-en.pdf p2.
- `hybrid/z01`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p12, wind-federated-forecasting.pdf p17, wind-federated-forecasting.pdf p12, wind-federated-forecasting.pdf p14.
- `vector/z01`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p17, wind-federated-forecasting.pdf p18, wind-federated-forecasting.pdf p17, wind-federated-forecasting.pdf p12.
- `hybrid/z02`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p17, wind-federated-forecasting.pdf p19, wind-federated-forecasting.pdf p17, wind-federated-forecasting.pdf p18.
- `vector/z02`: not all reference pages retrieved; retrieved: wind-federated-forecasting.pdf p17, gdpr-data-subject-rights-excerpt-en.pdf p3, wind-federated-forecasting.pdf p18, wind-federated-forecasting.pdf p17.

### Relevant evidence not ranked first

- `hybrid/t01`: first relevant page reciprocal rank = 0.333. See JSON for ranked passages.
- `vector/t02`: first relevant page reciprocal rank = 0.333. See JSON for ranked passages.
- `hybrid/t09`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `hybrid/t10`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `vector/t10`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `hybrid/t14`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `vector/t16`: first relevant page reciprocal rank = 0.333. See JSON for ranked passages.
- `hybrid/g06`: first relevant page reciprocal rank = 0.333. See JSON for ranked passages.
- `hybrid/g07`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.
- `vector/g07`: first relevant page reciprocal rank = 0.250. See JSON for ranked passages.
- `hybrid/g09`: first relevant page reciprocal rank = 0.333. See JSON for ranked passages.
- `vector/g09`: first relevant page reciprocal rank = 0.333. See JSON for ranked passages.
- `hybrid/g15`: first relevant page reciprocal rank = 0.500. See JSON for ranked passages.

## Reproduction metadata

```json
{
  "git_revision": "a40df7af1d182642ee7a3913dac6e0cf69ccf721",
  "python": "3.10.5",
  "packages": {
    "chromadb": "1.4.0",
    "langchain-community": "0.4.1",
    "langchain-huggingface": "1.2.0",
    "sentence-transformers": "5.2.0",
    "pypdf": "6.5.0",
    "pypdfium2": "5.16.0",
    "pdfplumber": "0.11.10"
  },
  "embedding_model": "intfloat/e5-small-v2",
  "model": null,
  "k": 4,
  "hybrid_candidate_k": 20,
  "rrf_constant": 60,
  "pipeline": {
    "chunking": "anchors-800-tables-v3",
    "context": "sentence-windows-v2",
    "context_neighbor_radius": 1,
    "max_evidence_chars": 18000,
    "tables": "pdfplumber ruled/bordered tables as separate chunks",
    "follow_up": "at most one conditional second retrieval",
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
      "chunks": 96,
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
      "chunks": 44,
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
    "langchain_runner/chunking.py": "1f90b171208b27bc3f1b3c729f404bbcf518cf0f4ab8f2a710b28daecd59a34c",
    "langchain_runner/events.py": "8df4846fcf9fac0a44e64f009a182ffa8d006bb9cb481909b46a4931b28e71c9",
    "langchain_runner/extraction.py": "e4763ca97177dc0ac5d90898818c169845a7638051cf509fcb909fba18fa0c2a",
    "langchain_runner/grounding.py": "70223a1b24ca951d4c6d89adbd43da9d7bf2306a395e3b58db7e2cb840ac1ecf",
    "langchain_runner/prompts.py": "bc9f51922e966f529f970c9b2e414fbc948e9c205b6671c0473517fe72407f0f",
    "langchain_runner/qa.py": "9c1963961c25fa7b0e206a94083ec52f2d04100bfe25bbd969b7fbb73c8057a3",
    "langchain_runner/retrieval.py": "b4ded54dbd797c705296fcfd0b8405b12feed15714f672adf0fb4e028186a586",
    "langchain_runner/summarize.py": "b71ec4d992bf91c254bbad4c2f459ae1e23a4eb02a4c6b3ee019b32273d753c8",
    "langchain_runner/tables.py": "7c7ef38dc0d9094fbb4a3be203807613e6dcee55f86bb6a6b79a9da8d65b642b",
    "langchain_runner/usage.py": "2af23e53f9e5bf74cc449460b82ea10dffad837d79b98382d59f86efabd298e9",
    "langchain_runner/vectorstore.py": "438b1e4068499ac0c9517a4aa371630f5a8de5ecdd4e2177e3e0d5173a66486e",
    "evaluation/__init__.py": "bb1345fccb0336c81543906dda90d08be9f6eec8306069bc42d86f9661a15587",
    "evaluation/compare.py": "c1698dba41bc712b5fbc2a7274421efbb6ce2c48fbafd826fd77d8a4f27904c9",
    "evaluation/fixtures.py": "76e239cbedf816d4a7628618584a895046c89f1f9f8bd106840a731135cefe19",
    "evaluation/metrics.py": "6aa534f17e0e3d421673b6d7764c887344e43649fc736c5674050ba5b38cc40a",
    "evaluation/run.py": "c714489d4148dfde174abeb6f899426b75ce20266a00fc5c54c2427da393828b"
  },
  "setup_seconds": 7.059143749999748,
  "timing": "warm index; excludes setup, includes Python retrieval overhead; sequential single trial"
}
```
