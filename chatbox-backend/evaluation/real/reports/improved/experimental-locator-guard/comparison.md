# Baseline versus improved pipeline

Strict comparison keeps original references. Equivalent comparison rescores BOTH reports with the same additional annotations; no answers are changed. All changes were developed on this dataset, not a held-out test.

Candidate pipeline: {"chunking": "anchors-800-v1", "context": "sentence-windows-v2", "context_neighbor_radius": 1, "max_evidence_chars": 18000, "verification": "independent claims, exact quotes and number presence"}. Changes combine context expansion and claim verification (and chunking, where the version differs). This is not an ablation attributing gains to a single change.
Under equivalent references, recall measures necessary evidence groups (any accepted page per group), not a count of all alternative pages.

## strict

| Run | Strategy | Errors | Page recall@4 | Reference phrase match | Citation precision | Citation recall | False refusal | Correct refusal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | hybrid | 0 | 0.889 (n=36) | 0.778 (n=36) | 0.922 (n=32) | 0.819 (n=36) | 0.111 (n=36) | 1.000 (n=4) |
| baseline | vector | 0 | 0.861 (n=36) | 0.694 (n=36) | 0.867 (n=30) | 0.736 (n=36) | 0.167 (n=36) | 1.000 (n=4) |
| candidate | hybrid | 0 | 0.889 (n=36) | 0.861 (n=36) | 0.919 (n=33) | 0.833 (n=36) | 0.083 (n=36) | 1.000 (n=4) |
| candidate | vector | 0 | 0.861 (n=36) | 0.889 (n=36) | 0.924 (n=33) | 0.833 (n=36) | 0.083 (n=36) | 1.000 (n=4) |

## equivalent

| Run | Strategy | Errors | Page recall@4 | Reference phrase match | Citation precision | Citation recall | False refusal | Correct refusal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | hybrid | 0 | 0.889 (n=36) | 0.778 (n=36) | 0.922 (n=32) | 0.819 (n=36) | 0.111 (n=36) | 1.000 (n=4) |
| baseline | vector | 0 | 0.861 (n=36) | 0.694 (n=36) | 0.883 (n=30) | 0.736 (n=36) | 0.167 (n=36) | 1.000 (n=4) |
| candidate | hybrid | 0 | 0.889 (n=36) | 0.861 (n=36) | 0.919 (n=33) | 0.833 (n=36) | 0.083 (n=36) | 1.000 (n=4) |
| candidate | vector | 0 | 0.861 (n=36) | 0.889 (n=36) | 0.924 (n=33) | 0.833 (n=36) | 0.083 (n=36) | 1.000 (n=4) |

## Latency and model usage

| Run | Strategy | Median / p95 seconds | Model calls | Input / output tokens |
| --- | --- | --- | --- | --- |
| baseline | vector | 0.823 / 1.270 | 42 | 41039 / 2346 |
| baseline | hybrid | 0.763 / 1.368 | 42 | 42580 / 2329 |
| candidate | vector | 1.861 / 2.728 | 76 | 116200 / 8061 |
| candidate | hybrid | 1.851 / 2.775 | 77 | 116367 / 8226 |
