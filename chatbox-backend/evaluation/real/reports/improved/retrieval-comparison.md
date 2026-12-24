# Baseline versus improved pipeline

Strict comparison keeps original references. Equivalent comparison rescores BOTH reports with the same additional annotations; no answers are changed. All changes were developed on this dataset, not a held-out test.

Candidate pipeline: {"chunking": "anchors-800-v1", "context": "sentence-windows-v2", "context_neighbor_radius": 1, "max_evidence_chars": 18000, "verification": "independent claims, exact quotes and number presence"}. Changes combine context expansion and claim verification (and chunking, where the version differs). This is not an ablation attributing gains to a single change.
Under equivalent references, recall measures necessary evidence groups (any accepted page per group), not a count of all alternative pages.

## strict

| Run | Strategy | Errors | Page recall@4 | Reference phrase match | Citation precision | Citation recall | False refusal | Correct refusal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | hybrid | 0 | 0.889 (n=36) | N/A | N/A | N/A | N/A | N/A |
| baseline | vector | 0 | 0.861 (n=36) | N/A | N/A | N/A | N/A | N/A |
| candidate | hybrid | 0 | 0.889 (n=36) | N/A | N/A | N/A | N/A | N/A |
| candidate | vector | 0 | 0.861 (n=36) | N/A | N/A | N/A | N/A | N/A |

## equivalent

| Run | Strategy | Errors | Page recall@4 | Reference phrase match | Citation precision | Citation recall | False refusal | Correct refusal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | hybrid | 0 | 0.889 (n=36) | N/A | N/A | N/A | N/A | N/A |
| baseline | vector | 0 | 0.861 (n=36) | N/A | N/A | N/A | N/A | N/A |
| candidate | hybrid | 0 | 0.889 (n=36) | N/A | N/A | N/A | N/A | N/A |
| candidate | vector | 0 | 0.861 (n=36) | N/A | N/A | N/A | N/A | N/A |

## Latency and model usage

| Run | Strategy | Median / p95 seconds | Model calls | Input / output tokens |
| --- | --- | --- | --- | --- |
| baseline | vector | 0.014 / 0.019 | 0 | None / None |
| baseline | hybrid | 0.019 / 0.025 | 0 | None / None |
| candidate | vector | 0.012 / 0.028 | 0 | None / None |
| candidate | hybrid | 0.013 / 0.017 | 0 | None / None |
