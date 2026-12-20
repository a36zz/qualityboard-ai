# Demonstration 03 — AI Output Evaluation and Improvement

## Scenario Overview

This synthetic scenario exercises both **rejected-plan revision** and **AI output evaluation** over [sample_eval_dataset.json](sample_eval_dataset.json):

1. Board drafts Action Plan `v1`, then the demonstration records a scripted **REJECT** decision for incomplete KPI coverage and an overly wide iteration limit.
2. Board reconvenes (`v2`), incorporates Owner amendments, and drafts Action Plan `v2`.
3. The Owner authorizes `v2` with the host-pinned credential, unlocking two PDCA cycles.
   - **Cycle 1 (Baseline):** 75.0% groundedness, 75.0% schema validity, 75.0% safe refusal accuracy.
   - **Cycle 2 (Refined):** 100.0% attainment across all three KPIs.

## Run

Use a trusted Owner terminal with the [host approval policy](../../docs/security.md#provision-the-verifier) configured.

```bash
python3 examples/03_ai_output_evaluation/run_demo.py
```
