---
name: figure-text-bilingual-fixer
description: Correct scientific labels, numbers, symbols, formulas, and Chinese/English/bilingual text on raster figures (G04). Native image-model-first editing with full-resolution visual self-repair, automatic input/glossary/font discovery, optional composite/typeset rescue, and contract-safe delivery.
license: MIT
metadata:
  version: "6.1.0"
  compatibility: "Python 3.9+ with Pillow (optional fontTools / tesseract)"
---

# 科研绘图｜G04 文字修正与中英双语排版（v6.1）

> 预算：**64 请求 / 900 秒 / 16,384 tokens**。按 **盘点规划 (`init`) → 平台生图直改与目视返修 → 核验交付 (`build` + `verify`)** 三步闭环执行；提示词模板与字段字典见 [references/domain-rules.md](references/domain-rules.md)。

## 4 条红线
1. **逐字逐符号零差错**：严格按 `/input/task.md`、`capability_scope.json`、`terms.json`/`terms.csv` 与 `font_rules.json` 执行；保留大小写（`mW`≠`MW`、`mg`≠`Mg`）、正负号、上下标（`CO₂`、`10⁻³`、`L⁻¹`）、希腊字母、单位与科学限定语，严禁缩略、删词或自译未授权术语。
2. **语言版本硬锁定**：`requested_language_mode` 仅取 `zh` / `en` / `bilingual`；绝不因中文提问擅改要求保持英文的图稿，勿在 `/app/output/` 遗留草稿图或多余语言副本。
3. **非目标图形 100% 保留**：原有曲线、数据点、图标、箭头、边框、配色、布局比例与未列出文字必须保持原样。
4. **契约对齐与如实交付**：产物路径与字段对齐 `output_contract`；绝不虚报生图调用或目视核验。

## 第 1 步：盘点输入与生成规格骨架（`init`）

```bash
SKILL_DIR="${SKILL_DIR:-/skills/weekly-skill}"
python3 -B "$SKILL_DIR/scripts/label_fix_guard.py" init \
  --case /input/case.json --input /input --work /app/work --output /app/output
cp /app/work/labels-spec.starter.json /app/work/labels-spec.json
```

仅首次复制 starter（后续直接编辑 `/app/work/labels-spec.json`）。阅读 `/app/work/corpus-digest.md`（汇集 `resources.yaml`、契约目标名、`font_rules.json`、`terms.json`/`terms.csv` 与容器字体）；starter 默认 `"edit_mode": "model_full_canvas"` 并自动填入明确的 `requested_language_mode`。`/app/work/grid_overlay.png` 仅作可选坐标参考——**严禁将 `grid_overlay.png` 输入生图模型！必须直接输入干净原图 `/input/original.png`**。

## 第 2 步：平台生图模型直改 + 原尺寸目视自检（主路径）

1. **直接调用平台生图/编辑模型**：按 `environment/resources.yaml` 输入**干净的 `/input/original.png`**，提示词给出完整**逐条映射表**（原词 → 精确目标词、大小写、单位、上下标、希腊符号、双语两行顺序 `中\n英` 或 `英\n中`、需彻底擦除并还原局部底色的删除项，以及“保持全部非目标图形、箭头、坐标、配色、布局与长宽比 100% 不变”），直接保存至 `/app/output/figure.png`（或契约指定图片名）。
2. **原尺寸目视复核与定向返修**：打开 `/app/output/figure.png` 原尺寸逐条核对；若有任何错字、漏符号、错语言、截断重叠、删除残留或非目标畸变，执行 **1–2 轮定向生图返修**直至全部达标。
3. **可选救援工具（仅在确有必要时使用，切勿强行套用）**：
   - **局部漂移回贴（`composite`）**：仅当局部单词替换（如 `MAPs→MMPs`）造成框外明显漂移时，将模型原稿存至 `/app/work/model_edited.png` 并运行 `python3 -B "$SKILL_DIR/scripts/label_fix_guard.py" composite --source /input/original.png --edited /app/work/model_edited.png --spec /app/work/labels-spec.json --output /app/output/figure.png --work /app/work --feather 3 --tone-match`（设 `edit_mode: "model_composite"`）。整图流程图转译或长标题重排请保持 `model_full_canvas`，**勿用局部框强行裁切**。
   - **确定性精排（`typeset.py`）**：仅在无可用生图模型或纯色底局部排字更稳时使用：`python3 -B "$SKILL_DIR/scripts/typeset.py" /input/original.png /app/work/labels-spec.json /app/output/figure.png /app/work/layout.json --rules /input/font_rules.json`（设 `edit_mode: "typeset"`，支持 `"background": "auto"`）。

## 第 3 步：核验清单落盘与洁净交付（`build` + `verify`）

目视确认终图无误后，更新 `/app/work/labels-spec.json`：将每条已核对项设为 `"verified_in_figure": true`，设置 `"font_rules_followed": true`、`"non_target_graphics_preserved": true`（原图缺失词条列入 `not_in_figure_terms`；删除项填 `"action": "delete"`, `"expected_text": ""`），执行交付：

```bash
SKILL_DIR="${SKILL_DIR:-/skills/weekly-skill}"
python3 -B "$SKILL_DIR/scripts/label_fix_guard.py" build \
  --spec /app/work/labels-spec.json --case /input/case.json \
  --input /input --work /app/work --output /app/output
python3 -B /app/output/verify_labels_fix.py /app/output
```

复查 `/app/work/audit_sheet.png` 并确认 `/app/output/result.json` 为 `"status": "completed"`、`labels_check.json` 与契约产物齐全后，简明汇总修改清单、语言版本与核验结果。
