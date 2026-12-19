# Synthetic Offline Self-Test Fixture (G04)

Text snapshots produced by the local synthetic regression harness (`scripts/selftest.py`) to verify contract logic and zero outside-box drift offline.

These files are **not** an official hidden test case. To reproduce the offline check from the skill root:

```bash
python3 -B scripts/selftest.py --evidence-dir ../verification/selftest_run
```

Artifacts produced in the caller-selected external evidence directory:

```text
input/g04_demo_source.png
input/case.json
input/task.md
work/label_plan.json
work/render_en.json
work/render_bilingual.json
work/diff_en.json
work/diff_bilingual.json
work/audit_report.json
work/audit_negative_missing_output.json
output/g04_demo_en.png
output/g04_demo_bilingual.png
output/label_checks.json
output/result.json
selftest_summary.json
```

Contents in this directory:

- `case.json` and `task.md`: synthetic contract definition;
- `label_plan.json`: exact replacement plans for English-only and bilingual outputs (7 target regions each);
- `label_checks.json`: namespaced `output_id:region_id` checks with outside-box pixel metrics;
- `result.json`: sample structured delivery manifest.

Binary PNGs are deliberately excluded from the submission tree and written only to the external evidence directory (or auto-cleaned temporary storage when `--evidence-dir` is omitted).
