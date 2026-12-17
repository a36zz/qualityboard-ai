# Demonstration 03 — AI Output Evaluation and Improvement

## Scenario Overview

This synthetic scenario exercises both **rejected-plan revision** and **AI output evaluation** over [sample_eval_dataset.json](sample_eval_dataset.json):

1. Board drafts Action Plan `v1`, which the Owner explicitly **REJECTS** due to incomplete KPI coverage and overly wide iteration limits.
2. Board reconvenes (`v2`), incorporates Owner amendments, and drafts Action Plan `v2`.
3. Owner **APPROVES** `v2`, unlocking two PDCA cycles:
   - **Cycle 1 (Baseline):** 75.0% groundedness, 75.0% schema validity, 75.0% safe refusal accuracy.
   - **Cycle 2 (Refined):** 100.0% attainment across all three KPIs.

## Run

```bash
python3 examples/03_ai_output_evaluation/run_demo.py
```
