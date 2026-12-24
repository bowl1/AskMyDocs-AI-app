# Baseline versus improved pipeline

Strict comparison keeps original references. Equivalent comparison rescores BOTH reports with the same additional annotations; no answers are changed. All changes were developed on this dataset, not a held-out test.

Changes combine sentence-aware ingestion, same-page neighbor context, and claim verification. This is not an ablation attributing gains to a single change.
Under equivalent references, recall measures necessary evidence groups (any accepted page per group), not a count of all alternative pages.

## strict

| Run | Strategy | Errors | Page recall@4 | Reference phrase match | Citation precision | Citation recall | False refusal | Correct refusal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | hybrid | 0 | 0.889 (n=36) | N/A | N/A | N/A | N/A | N/A |
| baseline | vector | 0 | 0.861 (n=36) | N/A | N/A | N/A | N/A | N/A |
| candidate | hybrid | 0 | 0.875 (n=36) | N/A | N/A | N/A | N/A | N/A |
| candidate | vector | 0 | 0.708 (n=36) | N/A | N/A | N/A | N/A | N/A |
## equivalent

| Run | Strategy | Errors | Page recall@4 | Reference phrase match | Citation precision | Citation recall | False refusal | Correct refusal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | hybrid | 0 | 0.889 (n=36) | N/A | N/A | N/A | N/A | N/A |
| baseline | vector | 0 | 0.861 (n=36) | N/A | N/A | N/A | N/A | N/A |
| candidate | hybrid | 0 | 0.875 (n=36) | N/A | N/A | N/A | N/A | N/A |
| candidate | vector | 0 | 0.708 (n=36) | N/A | N/A | N/A | N/A | N/A |
