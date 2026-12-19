---
name: figure-text-bilingual-fixer
description: Correct scientific labels, symbols, formulas, units, and Chinese/English/bilingual text on raster figures (G04). Combines AI image-model editing with zero-drift feathered back-compositing (guaranteed outside_changed_pixels == 0, median tone-match, 3x zoomed audit sheets) and surgical Pillow typesetting (atomic scientific units/exponents/p-values/CI, strict bilingual_order, unedited keep-label protection, single-font cmap fallback, edge-clip auto-fit, vertical rotate_degrees, median auto-bg), plus spotless /app/output hygiene and contract-safe delivery.
license: MIT
metadata:
  version: "6.0.0"
  compatibility: "Python 3.9+ with Pillow (optional fontTools / tesseract)"
---

# 科研绘图｜G04 文字修正与中英双语排版（v6.0）

> 预算护栏：**64 请求 / 900 秒 / 16,384 tokens**。按 **盘点定位 (`init`) → 选轨改图与零漂移回贴 (`composite` / `typeset.py`) → 3× 放大目检与交付 (`build`)** 三步闭环，详尽字段字典与生图提示词模板见 [references/domain-rules.md](references/domain-rules.md)。

## 硬红线
1. **逐字逐符号零差错**：严格按 `/input/task.md`、`capability_scope.json`、`terms.json` 与 `font_rules.json` 执行；保留大小写（`mW`≠`MW`）、正负号、上下标（`CO₂`、`10⁻³`、`mol L⁻¹`）、希腊字母、统计标注（`p < 0.05`、`95% CI`）与科学限定语，严禁自译未授权术语或删减限定词。
2. **语言版本硬锁定与目录洁净**：`requested_language_mode` 取 `zh` / `en` / `bilingual`（双语顺序可用 `bilingual_order`: `zh-en`/`en-zh`）；仅交付指定语言版本，绝不因中文提问擅改英文图稿，也不在 `/app/output/` 残留草稿或错语副本。
3. **非目标图形与未改标签零破坏**：授权文字框外曲线、箭头、坐标、配色与未改标签（`action: "keep"`）100% 保持原样；文件名与顶层字段严格对齐 `/input/case.json` 的 `output_contract`。

## 第 1 步：盘点输入、自动定位与字体发现（`init`）

```bash
S=/skills/weekly-skill/scripts
python3 -B "$S/label_fix_guard.py" init --case /input/case.json --input /input --work /app/work --output /app/output
cp /app/work/labels-spec.starter.json /app/work/labels-spec.json
```

只首次复制 `starter.json`（勿覆盖后续修订）。阅读 `/app/work/corpus-digest.md`（汇集 `environment/resources.yaml`、契约目标名、容器可用中英字体、`font_rules.json`、`terms.json`/`terms.csv` 与可选 OCR 框），打开 `/app/work/grid_overlay.png` 直读像素框 `[左, 上, 右, 下]` 并标记 `protected_boxes`（邻近箭头/图例/曲线）。**`grid_overlay.png` 仅供读坐标，严禁传给生图模型！**

## 第 2 步：双轨改图与零漂移保护（按图稿复杂度二选一）

### 轨道 A（优先：复杂科研图、纹理背景、上下标公式、整图流程图翻译）
1. 查 `corpus-digest.md` 中的 `environment/resources.yaml`，将原始无网格图 `/input/original.png` 传入平台生图模型，按 `references/domain-rules.md` 模板给出精确修改清单（原词 → 权威目标词、目标语言/双语行序、禁改区域），存至 `/app/work/model_edited.png`（不虚报调用）。
2. 执行自动尺寸对齐 + **框内羽化零漂移回贴**（中位环色温对齐，数学保证 `outside_changed_pixels == 0`、`protected_mae == 0.0`，生成含 `Outside Changed / MAE / SSIM` 与 **3× 局部放大** 的 `/app/work/audit_sheet.png`）：

```bash
python3 -B "$S/label_fix_guard.py" composite \
  --source /input/original.png --edited /app/work/model_edited.png \
  --spec /app/work/labels-spec.json --output /app/output/figure.png \
  --work /app/work --feather 3 --tone-match
```

- 支持别名 `guard-composite`；未手填逐项 `box` 时可加 `--auto-boxes`；规格写 `"edit_mode": "model_composite"` 与 `"composite_report": "composite-report.json"`。整图节点随译文整体伸缩时可设 `"edit_mode": "model_full_canvas"` 并填 `protected_boxes` 核验 MAE。

### 轨道 B（确定性精排：纯色/已去字底图的精准横排、竖排或双语两行）
纯色底可省略 `--clean` 并设 `"background": "auto"`（框边中位底色采样）；纹理底存去字图至 `/app/work/clean.png`（可配 `erase_box` + `dark_ink_threshold`）。规格写 `"edit_mode": "typeset"`、`"typeset_report": "layout.json"`：

```bash
python3 -B "$S/typeset.py" /input/original.png /app/work/labels-spec.json /app/output/figure.png /app/work/layout.json \
  --rules /input/font_rules.json --clean /app/work/clean.png
```

自动取 `font_rules.json` 的 `px`/`pt` 交集最大字号，原子保护科学单位/指数/统计标注不断行（`100 μm`、`25 ± 0.5 °C`、`5.0 × 10⁻³ mol L⁻¹`、`p < 0.05`、`95% CI`），支持 `rotate_degrees`（`90`/`-90`/`270`）、防边裁切自适应缩字、单字体 cmap 校验与每行 `contrast_p10 >= 3.0`。

## 第 3 步：3× 目视放大复核与洁净交付（`build` + `verify`）

打开 `/app/work/audit_sheet.png` 与成图逐字复核拼写、正负号、上下标、单位、双语两行（共用缩写填 `shared_label_reason`，纠错双语填 `approved_secondary`）、删除项（`action: "delete"`, `expected_text: ""`）、未改锁定项（`action: "keep"`）及非目标图形零漂移；有缺陷则针对性返修（最多 2 轮）。全部确认后再置 `verified_in_figure`、`font_rules_followed`、`non_target_graphics_preserved` 为 `true`（未出现词条列入 `not_in_figure_terms`）：

```bash
python3 -B "$S/label_fix_guard.py" build --spec /app/work/labels-spec.json --case /input/case.json --input /input --work /app/work --output /app/output
python3 -B /app/output/verify_labels_fix.py /app/output
```

默认非阻断收敛（退出码 `0`，问题写入 `validation.json`，零漂移门禁严格拦截框外与保护区篡改）。自动对齐契约目标图名并清理 `/app/output/` 草稿与错语副本，确认 `BUILD PASS` 后在最终回复中简明汇总修改清单、语言版本与零漂移指标。
