# QualityBoard AI Demonstrations

This directory contains three self-contained, functional demonstrations using synthetic, non-sensitive datasets. Each demonstration executes the complete QualityBoard AI governance and PDCA lifecycle:

1. **Objective Intake** (Phase 01)
2. **Independent Executive Assessments** — CEO, CQO, CTO, CRO (Phase 02)
3. **Executive Board Meeting** (Phase 03)
4. **Versioned Strategic Action Plan** (Phase 04)
5. **Mandatory Owner Approval Gate** (Phase 05 — including rejection/revision in Scenario 03)
6. **PDCA Quality Loop Execution** (`Plan -> Do -> Check -> Act`)
7. **Quantitative KPI Evaluation** over synthetic inputs
8. **Persistent SQLite History & Hash-Chained Audit Verification**
9. **Professional English Executive Reporting**

## Scenarios

| Scenario | Directory | Key Highlight |
| :--- | :--- | :--- |
| 1. Software Quality Improvement | [01_software_quality_improvement](01_software_quality_improvement/README.md) | Two-cycle test pass rate, lint, and coverage remediation over synthetic telemetry |
| 2. Data Quality Monitoring | [02_data_quality_monitoring](02_data_quality_monitoring/README.md) | Batch schema validation, null-rate, and duplicate-ID detection across synthetic batches |
| 3. AI Output Evaluation and Improvement | [03_ai_output_evaluation](03_ai_output_evaluation/README.md) | Scripted rejection of plan v1, credential-verified approval of v2, and measured groundedness, schema compliance, and safe refusal |

## Running a Demonstration

```bash
python3 examples/01_software_quality_improvement/run_demo.py
python3 examples/02_data_quality_monitoring/run_demo.py
python3 examples/03_ai_output_evaluation/run_demo.py
```

By default, each demo writes isolated runtime SQLite databases and generated Markdown reports into `.demo_output/` (gitignored) inside its directory, or into any `--workspace` path you pass.

Run the demos from a trusted Owner terminal with the [host Owner policy](../docs/security.md) configured. They present the proposed plan and pause for Owner approval. Their measurements use synthetic inputs.
