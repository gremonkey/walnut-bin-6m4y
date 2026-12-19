---
name: research-data-visualizer
description: >-
  Publication-grade scientific data visualization engine for CSV/TSV/JSON and
  read-only SQLite inputs. Enforces exact-N provenance, Okabe-Ito colorblind-safe
  encoding, zero-baseline bars, explicit SD/SE/Student-t 95% CI/IQR error bars,
  glyph-bbox zero-clipping & edge-ink layout audits, editable SVG + vector PDF +
  300-DPI PNG export, CVD/grayscale audit, bilingual captions, and contract QA.
license: MIT
metadata:
  version: "6.0.0"
  compatibility: "Python 3.9+ with Matplotlib and Pillow for full rendering; optional SciPy"
---

# 科研数据可视化与出版级图注引擎（v6.0.0）

先明确每幅图要回答的科学问题与对比维度，区分独立观测、配对重复测量、技术重复与已汇总量，再确定图型、坐标尺度、误差定义与无障碍编码，确保全部绘图数值可回溯至 `/input` 源表。

## 一、标准 3 步闭环（`init` → 填写规格 → `build` → `verify`）

保持 `/input` 与技能目录只读，独立设置工作目录与输出目录（预算 64 req / 900s）：

```bash
SKILL_DIR="${SKILL_DIR:-/skills/weekly-skill}"
INPUT="${INPUT:-/input}"
CASE="${CASE:-$INPUT/case.json}"
WORK="${WORK:-/app/work}"
OUT="${OUT:-/app/output}"
ENGINE="$SKILL_DIR/scripts/viz_engine.py"
SPEC="$WORK/viz-spec.json"

# 1) 只读画像 CSV/TSV/JSON/SQLite，生成 32 KB 摘要、starter 与早期检查点
python3 -B "$ENGINE" init --case "$CASE" --input "$INPUT" --work "$WORK" --output "$OUT"
cp "$WORK/viz-spec.starter.json" "$SPEC"

# 2) 渲染出版图件、图注、绘图数据摘要与无障碍/零裁剪审计
python3 -B "$ENGINE" build --case "$CASE" --input "$INPUT" --work "$WORK" --output "$OUT" \
  --spec "$SPEC" --index "$WORK/material-index.json"

# 3) 独立核验输入不可变性、交付哈希与图件完整性
python3 -B "$OUT/verify_delivery.py" --input-dir "$INPUT" --with-domain --report "$WORK/delivery-review.json"
```

执行 `init` 后，阅读 `$CASE`（`case_id`、`output_contract`、`status` 枚举）、`$WORK/data-profile.json` 与 `$WORK/corpus-digest.md`，精修 `$SPEC`（切勿盲用 starter）。完整字段模板见 [assets/viz-spec-template.json](assets/viz-spec-template.json) 与 [references/domain-rules.md](references/domain-rules.md)。

## 二、核心可视化编码与防错铁律（`$SPEC`）

1. **图型匹配研究设计**：相关用 `scatter`（自动 OLS + 95% CI 阴影带 + 避让角注）；分布用 `box`/`violin`/`histogram`（小样本开 `show_points: true`）；均值/误差对比用 `bar_with_error`（强制 `y=0` 基线，`truncated_baseline: false`）或非零基线 `point_summary`（支持单观测 `n=1` 优雅不画误差线）；时间/剂量趋势用 `line`（ISO 日期轴自动真实间隔，共用日程设 `shared_x: true`，重复 `x` 声明 `replicates: "mean"|"median"`）；同对象前后测用 `paired`（填 `pair_id` + `group_order`）；相关矩阵用 `heatmap_corr`（2–18 列，输出 `correlation-cells.csv` 与 `pairwise_n_ledger` 区分 `insufficient_n` 与 `constant_variable`）。SQLite 表须补 `table_name`；`group_order` 自动兼容整数/浮点等价标签（`"1"` ↔ `"1.0"`）。
2. **显式误差定义、实测零与缺口保真**：误差线明确标 `ci95`（Student-t 95% CI）/ `sd` / `se` / `iqr` / `none`（同时兼容 `error_bar`/`error_mode` 别名），逐组写入 `error_bar_ledger`（含精确 `n`、零离散与单观测说明）。双因子图严格区分**实测零**、`unobserved` 与 `no_valid_value`：≤ 36 组合逐格标 `NA`，> 36 组合在图注引导查 `figure_data_summary.csv` 中 `detail_kind=empty_cell`。
3. **字形边界防裁剪审计与可编辑导出**：锁定 `svg.fonttype='none'` 与 `pdf.fonttype=42`，同步导出 `.svg` + `.pdf` + 300-DPI `.png`、`figure_composite.png`、`accessibility-audit.json` 与独立复画脚本 `plot_repro.py`；渲染后自动执行 300-DPI PNG 边缘像素与文本字形框碰撞审计（`layout_audit`），零裁剪落盘。

## 三、`output_contract` 合规与交付核对

- **契约精准对齐**：`result.json` 自动锁定 `case_id` 与 `status` 枚举；若 `required_files` 含 `figures/` 前缀、预览页或 `accessibility_audit.json`，引擎自动镜像；其余自定义文件用 `file_map` 映射，自定义顶层键用 `contract_fields`（或 `result_extra`）填入。
- **软告警与硬失败分离**：叙述性提示、布局提醒等记入 `warnings[]`，不误降级为 `partial`；仅零图件成功渲染、缺失必交件或契约校验失败时标记 `partial`。
- **交付抽检**：核对 `validation.json`（`passed=true` 且 `layout_audit.all_passed=true`）、`figure_composite.png`、`figure_data_summary.csv`、`figure-captions.md` 与单图 PNG/SVG/PDF。
