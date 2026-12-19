# Scientific Figure Label Repair & Bilingual Layout Toolkit (G04)

[中文说明](README.zh-CN.md) · [Submission Statement](SUBMISSION.md) · [Runtime Entry](SKILL.md)

`figure-text-bilingual-fixer` is a reusable Agent Skill focused on **contract-first text truth verification and zero-collateral pixel preservation**. This Agent Skill executes deterministic and hybrid label updates on scientific figures so supplied strings, units, and bilingual pairs land cleanly on the canvas without perturbing underlying plots or diagrams.

This package targets scientific figure label correction (`challenge-f2630d48`): `SKILL.md` defines the runtime protocol, `SUBMISSION.md` documents the design and verification record, and all bundled files are clean UTF-8 text resources.

## Operational Workflow

Generic image redrawing frequently drops qualifiers, corrupts scientific exponents (`m⁻² s⁻¹`, `CO₂`, `ΔG‡`, `µ`/`μ`), translates English-only figures because the prompt is Chinese, or shifts protected arrows and data marks. This skill replaces freeform redrawing with five verifiable stages:

1. **Contract Intake**: Inspect `/input/case.json`, `/input/task.md`, and `output_contract` via `scripts/g04.py brief` to establish authoritative filenames, canvas dimensions, and language modes.
2. **Exact Ground-Truth Plan**: Record every target region (`id`, `source_text`, exact `expected`, bilingual `expected_zh`/`expected_en`, pixel `bbox`, line plan, and protected artwork list) in `/app/work/label_plan.json`.
3. **Minimal-Box Editing**: Prefer hybrid **erase-only background cleanup → deterministic exact typesetting** (`scripts/g04.py render`) whenever a runtime image editor is available, or deterministic overlay on flat safe boxes when no image editor is present.
4. **Visual Inspection & Reporting**: Inspect every produced image directly, populate namespaced `output_id:region_id` records in `label_checks.json`, and assemble contract-compliant `result.json`.
5. **Independent Audit**: Run `scripts/g04.py audit` to verify required files, schema fields, exact character alignment, bilingual completeness, readable image format, and outside-box pixel stability.

## Component Summary

| Module | Role | Scope / Guarantee |
|---|---|---|
| `SKILL.md` | Runtime entry & rules | Priority rules, prompt templates, error recovery matrix, and 900 s / 64-call budget discipline |
| `scripts/g04.py` | Core CLI (`brief`, `init-plan`, `wrap`, `grid`, `render`, `audit`) | Intake, unit-safe wrapping, coordinate overlay, Pillow typesetting, and independent auditing |
| `scripts/g04_common.py` | Stdlib helper library | Conservative contract discovery, CJK/Latin display-width model, break protection, semantic equality |
| `references/TYPOGRAPHY_RULES.md` | Scientific notation guide | Chemical formulas, negative powers, Greek/micro glyphs, bilingual scale defaults |
| `references/IMAGE_EDIT_PLAYBOOK.md` | Image-tool playbook | Erase-only & direct-edit prompt skeletons, mask margins, tool ledger, acceptance checks |
| `references/OUTPUT_AND_AUDIT.md` | Output & audit spec | Schema invariants for plans, checks, results, and outside-box pixel metrics |
| `resources/typography_policy.json` | Machine-readable defaults | Fallback policy only; real case inputs always take precedence |
| `scripts/selftest.py` | Offline regression harness | Synthetic three-panel fixture (non-official) testing positive and negative controls |

## Dependencies & Runtime Usage

`brief`, `init-plan`, `wrap`, and structural contract auditing require only the Python 3.10+ standard library. Optional packages extend raster support:

- **Pillow** (`>=10`): required for `grid`, `render`, and outside-box pixel diagnostics.
- **fontTools** (`>=4.40`, optional): enables exact per-glyph Unicode cmap fallback.
- **Matplotlib** (`>=3.7`, optional): provides bundled DejaVu Sans fallback when system fonts lack scientific glyphs.

Standard Harbor invocation (`/skills/weekly-skill`, `/input`, `/app/work`, `/app/output`):

```bash
export SKILL_DIR=/skills/weekly-skill
export PYTHONDONTWRITEBYTECODE=1

python3 -B "$SKILL_DIR/scripts/g04.py" brief --input /input --work /app/work
python3 -B "$SKILL_DIR/scripts/g04.py" init-plan --input /input --work /app/work

python3 -B "$SKILL_DIR/scripts/g04.py" render \
  --plan /app/work/label_plan.json --output-id <id> \
  --base /app/work/clean_base_<id>.png --out /app/output/<contract-file>.png \
  --report /app/work/render_<id>.json

python3 -B "$SKILL_DIR/scripts/g04.py" audit \
  --input /input --output /app/output --work /app/work \
  --report /app/work/audit_report.json
```

## Package Layout

```text
.
├── SKILL.md
├── SUBMISSION.md
├── README.md
├── README.zh-CN.md
├── LICENSE.txt
├── requirements-optional.txt
├── scripts/
│   ├── g04.py
│   ├── g04_common.py
│   └── selftest.py
├── references/
│   ├── TYPOGRAPHY_RULES.md
│   ├── IMAGE_EDIT_PLAYBOOK.md
│   └── OUTPUT_AND_AUDIT.md
├── resources/
│   └── typography_policy.json
└── examples/
    └── selftest_fixture/
```

No binary image or office files are stored inside the package. Running `python3 -B scripts/selftest.py` writes temporary verification images outside the skill tree and cleans them up automatically unless `--evidence-dir` is given.

## Offline Verification Summary

Verified locally in an offline Python 3.14 + Pillow 12 + fontTools environment on the synthetic 1500x1000 three-panel fixture:

- **13 / 13** assertions passed (`all_passed=True`).
- **English output**: 7 / 7 labels exact-matched; `1500×1000` canvas unchanged; **0** changed pixels outside target boxes (`max_abs_diff = 0`).
- **Bilingual output**: 7 / 7 Chinese–English labels rendered with exact supplied text; canvas unchanged; **0** changed pixels outside target boxes (`max_abs_diff = 0`).
- **Audit controls**: complete deliverable passes (`ok=true`); negative control with a missing required file fails as expected (`exit=1`).

Note: These results reflect the self-authored synthetic fixture only, not hidden benchmark scores. Because no external image-generation backend is bundled in the offline test environment, the deterministic rendering and audit pipeline is exercised locally while the model-assisted erase/edit route is invoked only when a real image-editing tool exists in the target runtime.

See [LICENSE.txt](LICENSE.txt) (MIT).
