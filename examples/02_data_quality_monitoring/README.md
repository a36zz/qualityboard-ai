# Demonstration 02 — Data Quality Monitoring

## Scenario Overview

This synthetic scenario verifies schema completeness, ID uniqueness, and domain constraints across two batches in [sample_dataset.json](sample_dataset.json):

- **Batch 1 (Cycle 1):** Contains 1 duplicate `event_id`, 1 null `sku`, and 1 negative quantity (`UNKNOWN` status). CQO flags all 3 KPIs as `FAIL` and persists findings.
- **Batch 2 (Cycle 2):** Cleaned upstream payload achieves 0.0% nulls, 0 duplicates, and 100.0% domain validity, passing all KPIs.

## Run

Use a trusted Owner terminal with the [host approval policy](../../docs/security.md#provision-the-verifier) configured.

```bash
python3 examples/02_data_quality_monitoring/run_demo.py
```
