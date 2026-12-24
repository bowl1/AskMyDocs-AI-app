# LLM judge report

Judge: `deepseek-chat` (judge-v1). Graded report: `evaluation/real/reports/guardrails/qa.json`. Generated: 2026-12-24T22:45:13.715352+00:00.

**The judge uses the same model family as the answer generator, so shared blind spots are likely. Treat these as provisional grades.**

**Not calibrated: no human labels were supplied, so the judge's own error rate is unknown.**

Refusals are graded by rule. Completeness and faithfulness apply only to answered questions, so denominators differ.

## hybrid

Cases: 40; skipped: 0.

| Measure | Graded | Best | Partial | Worst |
| --- | --- | --- | --- | --- |
| correctness | 40 | correct: 40 | partial: 0 | incorrect: 0 |
| completeness | 36 | complete: 35 | partial: 1 | missing: 0 |
| faithfulness | 36 | faithful: 36 | partial: 0 | unfaithful: 0 |

## Answers below the top grade, or not matching the phrase check

- `hybrid/t15`: correct, partial, faithful; phrase match: 0.0. Section 6.2 hybrid LSTM–MLP architecture is correctly described and supported by C1. However, the Section 9.2 limitation (clean dataset; client drop-out, communication failures, variable data quality) is omitted and declared not found.
