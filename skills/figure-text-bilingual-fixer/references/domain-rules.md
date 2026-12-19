# G04 科研图文字修正与中英双语排版 — 领域规则、提示词模板与字段字典（v6.1）

## 1. 主路径：平台生图/编辑模型精确提示词模板
调用 `environment/resources.yaml` 声明的平台生图/编辑模型时，**务必直接输入干净的 `/input/original.png`（严禁输入带网格线的 `grid_overlay.png`）**，并按以下结构编写提示词：

```text
Edit ONLY the specified text labels in this scientific figure. Keep ALL non-target graphics,
curves, data points, icons, arrows, borders, layout, aspect ratio, colors, and unlisted text
100% identical to the original image.

Target language mode: <zh | en | bilingual>
Typography constraints: <font_family / crisp anti-aliased rendering / balanced size / no overlap or clipping>

Exact label mapping table (follow spelling, case, units, subscripts/superscripts, Greek symbols verbatim):
1. [Region / Position]: "<original_text>" -> "<exact target text or 2-line bilingual text>"
2. [Region / Position]: "<original_text>" -> REMOVE completely and restore the clean local background

Hard rules:
- Do NOT abbreviate, paraphrase, or drop qualifiers/units (e.g., preserve mW vs MW, mg vs Mg, minus sign, Greek letters, p < 0.001, 95% CI).
- For full-flowchart translation or longer titles, neatly wrap or slightly adjust box spacing so all characters remain crisp, legible, and unobstructed without cutting off text.
- Do NOT translate terms not listed above or alter arrows/legends/axis ticks.
- Output at crisp high resolution matching the original aspect ratio.
```

生图返回后，**直接原尺寸目视核对 `/app/output/figure.png`**；若存在错字、漏符号、截断、重叠或非目标图形偏移，定向返修 1–2 轮。仅在局部单词替换出现可见框外漂移时，才选用 `label_fix_guard.py composite` 做局部羽化回贴。

## 2. 核验与排版核心规则
1. **词表方向与覆盖**：
   - `terms.json` / `terms.csv` 含显式 `source/target`（或 `original/replacement`、`before/after`）时严格按给定方向；
   - 仅含 `en/zh` 双列时，目标语言为 `en` 按 `zh → en` 核验，为 `zh` 按 `en → zh` 核验；
   - 原图中确实不存在的参考词条列入 `labels-spec.json` 的 `not_in_figure_terms`，切勿静默伪造。
2. **双语与删除特例**：
   - `requested_language_mode == "bilingual"` 时，普通译文设两行 `display_text`（如 `"特征提取\nFeature Extraction"`）；
   - 双语同时纠错时保持 `original_text`，设 `approved_secondary` 与两行 `display_text`；
   - 中英共用科学符号/缩写（如 `MMPs`、`pH`、`DNA`）填写 `shared_label_reason` 即可单行保留；
   - 删除标签或冗余阈值设 `action: "delete"`、`expected_text: ""`、`display_text: ""`。
3. **可选救援工具（`composite` 与 `typeset.py`）**：
   - `composite` 对模型输出执行 LANCZOS 尺寸对齐、2px 边缘中位色温校准（`--tone-match`）与向内羽化回贴，数学保证 `outside_changed_pixels == 0`；
   - `typeset.py` 面向纯色/已去字底图，支持 `"background": "auto"` 自动采样中位底色、科学计数法/复合单位/p-value/CI 原子不断行、FontTools cmap 核查与每行核心像素对比度 `contrast_p10 >= 3.0`。
4. **硬错误 vs 软警告**：
   - 仅真正阻断交付的缺陷（缺失/损坏/空白/未变化图、空 `labels[]`、非法语言模式、未目视核验 `verified_in_figure != true`、契约缺件）会标记 `status: "partial"`；
   - 词表差异、保护区 MAE 提示、全画布尺寸变化等仅记录在 `warnings[]`，绝不误伤有效成品图（如需严格门禁可加 `--strict`）。

## 3. `labels-spec.json` 核心字段速查
| 字段 | 适用模式 | 说明 |
|---|---|---|
| `edit_mode` | 通用 | `model_full_canvas`（默认，平台生图直改）/ `model_composite`（可选局部回贴）/ `typeset`（可选 Pillow 精排）/ `external` |
| `requested_language_mode` | 通用 | `zh` / `en` / `bilingual`（`init` 在语境明确时自动预填） |
| `protected_boxes` | 可选 | 需关注漂移的邻近图形像素框 `[[x1,y1,x2,y2], ...]` |
| `not_in_figure_terms` | 可选 | `terms.json`/`terms.csv` 中确认未出现在原图的词条清单 |
| `labels[].box` | 仅 `composite`/`typeset` | 目标修改像素框 `[左, 上, 右, 下]`（全画布直改无需填写） |
| `labels[].verified_in_figure` | 通用 | 必须在实际目视查看终图并核对逐字无误后设为 `true` |
| `contract_fields` | 通用 | 案例 `output_contract` 要求的附加顶层字段 |
