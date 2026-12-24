# Baseline versus improved pipeline

Strict comparison keeps original references. Equivalent comparison rescores BOTH reports with the same additional annotations; no answers are changed. All changes were developed on this dataset, not a held-out test.

Changes combine sentence-aware ingestion, same-page neighbor context, and claim verification. This is not an ablation attributing gains to a single change.
Under equivalent references, recall measures necessary evidence groups (any accepted page per group), not a count of all alternative pages.

## strict

| Run | Strategy | Errors | Page recall@4 | Reference phrase match | Citation precision | Citation recall | False refusal | Correct refusal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | hybrid | 0 | 0.889 (n=36) | 0.778 (n=36) | 0.922 (n=32) | 0.819 (n=36) | 0.111 (n=36) | 1.000 (n=4) |
| baseline | vector | 0 | 0.861 (n=36) | 0.694 (n=36) | 0.867 (n=30) | 0.736 (n=36) | 0.167 (n=36) | 1.000 (n=4) |
| candidate | hybrid | 0 | 0.889 (n=36) | 0.833 (n=36) | 0.919 (n=31) | 0.778 (n=36) | 0.139 (n=36) | 1.000 (n=4) |
| candidate | vector | 0 | 0.861 (n=36) | 0.806 (n=36) | 0.887 (n=31) | 0.750 (n=36) | 0.139 (n=36) | 1.000 (n=4) |
## equivalent

| Run | Strategy | Errors | Page recall@4 | Reference phrase match | Citation precision | Citation recall | False refusal | Correct refusal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | hybrid | 0 | 0.889 (n=36) | 0.778 (n=36) | 0.922 (n=32) | 0.819 (n=36) | 0.111 (n=36) | 1.000 (n=4) |
| baseline | vector | 0 | 0.861 (n=36) | 0.694 (n=36) | 0.883 (n=30) | 0.736 (n=36) | 0.167 (n=36) | 1.000 (n=4) |
| candidate | hybrid | 0 | 0.889 (n=36) | 0.833 (n=36) | 0.919 (n=31) | 0.778 (n=36) | 0.139 (n=36) | 1.000 (n=4) |
| candidate | vector | 0 | 0.861 (n=36) | 0.806 (n=36) | 0.887 (n=31) | 0.750 (n=36) | 0.139 (n=36) | 1.000 (n=4) |
