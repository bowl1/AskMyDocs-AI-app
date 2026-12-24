# Baseline versus improved pipeline

Strict comparison keeps original references. Equivalent comparison rescores BOTH reports with the same additional annotations; no answers are changed. All changes were developed on this dataset, not a held-out test.

Candidate pipeline: {"chunking": "anchors-800-tables-v2", "context": "sentence-windows-v2", "context_neighbor_radius": 1, "max_evidence_chars": 18000, "tables": "pdfplumber ruled/bordered tables as separate chunks", "follow_up": "at most one conditional second retrieval", "verification": "independent claims, exact quotes and number presence"}. Changes combine every pipeline difference listed here. This is not an ablation attributing gains to a single change.
Under equivalent references, recall measures necessary evidence groups (any accepted page per group), not a count of all alternative pages.

## strict

| Run | Strategy | Errors | Page recall@4 | Reference phrase match | Citation precision | Citation recall | False refusal | Correct refusal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | hybrid | 0 | 0.889 (n=36) | 0.778 (n=36) | 0.922 (n=32) | 0.819 (n=36) | 0.111 (n=36) | 1.000 (n=4) |
| candidate | hybrid | 0 | 0.861 (n=36) | 0.972 (n=36) | 0.940 (n=36) | 0.944 (n=36) | 0.000 (n=36) | 1.000 (n=4) |

## equivalent

| Run | Strategy | Errors | Page recall@4 | Reference phrase match | Citation precision | Citation recall | False refusal | Correct refusal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | hybrid | 0 | 0.889 (n=36) | 0.778 (n=36) | 0.922 (n=32) | 0.819 (n=36) | 0.111 (n=36) | 1.000 (n=4) |
| candidate | hybrid | 0 | 0.861 (n=36) | 0.972 (n=36) | 0.940 (n=36) | 0.944 (n=36) | 0.000 (n=36) | 1.000 (n=4) |

## Latency and model usage

| Run | Strategy | Median / p95 seconds | Model calls | Input / output tokens |
| --- | --- | --- | --- | --- |
| baseline | hybrid | 0.763 / 1.368 | 42 | 42580 / 2329 |
| candidate | hybrid | 2.147 / 3.538 | 88 | 144459 / 9050 |
