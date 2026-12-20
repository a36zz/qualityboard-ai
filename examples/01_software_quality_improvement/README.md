# Demonstration 01 — Software Quality Improvement

## Scenario Overview

This synthetic scenario demonstrates how QualityBoard AI governs a software quality remediation workflow across two PDCA iterations using [sample_metrics.json](sample_metrics.json).

- **Cycle 1 (Baseline):** 43/50 unit tests passing (86.0%), 6 static lint violations, 78.5% line coverage -> All three KPIs fail and the cycle records open findings.
- **Cycle 2 (Remediation):** 54/54 unit tests passing (100.0%), 0 lint violations, 92.0% line coverage -> All 3 KPIs pass with checksummed evidence, advancing the objective to `COMPLETED` (after reaching full attainment within authorized bounds).

## Run

Use a trusted Owner terminal with the [host approval policy](../../docs/security.md#provision-the-verifier) configured.

```bash
python3 examples/01_software_quality_improvement/run_demo.py
```

Generated reports and SQLite state are written cleanly into `examples/01_software_quality_improvement/.demo_output/` (gitignored).
