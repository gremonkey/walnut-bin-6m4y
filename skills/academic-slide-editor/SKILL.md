---
name: academic-slide-editor
description: Targeted in-place academic PPTX editor with body_idx-free title/bullet targeting, rich-text run & dynamic-field preservation, sequential multi-edit readback consistency, table-cell & surgical chart point/title/workbook dual-sync (bar/line/pie/scatter + signed-bar autoZero), aspect-fit image replacement, untouched-slide XML guard, non-blocking PDF pixel-diff & auto-reverting post-edit overflow/collision refit, plus from_template creation.
license: MIT
metadata:
  version: "6.0.0"
  compatibility: "Python 3.9+ with python-pptx, Pillow (optional PyMuPDF / LibreOffice)"
---

# 学术演示稿精准修订引擎（Academic Slide Editor v6.0）

> 预算护栏：**64 请求 / 900 秒 / 16,384 tokens**。两命令闭环：**原稿盘点 (`init`) → 编写局部修订规格 (`deck-spec.json`) → 原位构建、回读验真与几何验收 (`build`)**；样例见 [assets/deck-spec-template.json](./assets/deck-spec-template.json)，字段字典见 [references/domain-rules.md](./references/domain-rules.md)。

## 核心原则
1. **原位精准修订 + 未改页零漂移**：定点更新原对象（保留字体、粗体、上下标、超链接、动态页码域与换行）；未列入 `slides[]` 的页面保持 XML/图片/图表 SHA-256 与讲稿 100% 不变，并自动备份 `starting_deck_backup.pptx`。
2. **非阻断落盘 + 软告警自纠**：合法修订忠实执行，弱锚点、超轴限值、跨对象旧数残留及像素/遮挡提示均入 `warnings[]`（`anchor_status: "unverified_warning"`），绝不将有效成稿降级为 `partial`。
3. **二次回读与顺序一致性验真**：重开成稿校验未改页 XML 哈希、同一文本框/表格单元连续多步补丁的逐步状态转移与终态一致（`reopened_match`），以及原生图表 `<c:numCache>` 与内嵌 `.xlsx` 双向一致（`workbook_verified`）。
4. **双模式与弹性定位**：支持修订/追加已有稿（`mode: "edit_existing"` + `action: "append"`）及套模板新建（`mode: "from_template"`）；支持免 `body_idx` 的页级 `title` / `bullets[]`（自动定位标题/正文框并保样式增删条数）与按整数 `shape_id` 的外科级 `patches[]`。

## 第 1 步：盘点原稿与对象编号（`init`）

```bash
S=/skills/weekly-skill/scripts/ppt_engine.py
python3 -B "$S" init --case /input/case.json --input /input --work /app/work --output /app/output
cp /app/work/deck-spec.starter.json /app/work/deck-spec.json
```

仅首次复制草稿。阅读 `/app/work/corpus-digest.md` 与 `/app/work/pptx-inventory.json`，核对每页对象整数 `shape_id`、表格 0 起算 `cells` 坐标及原生图表 `labels`/`series`，交叉排查同一更新数值是否在标题、正文、表格、图表与讲稿中同步联动。

## 第 2 步：编写 `deck-spec.json`
- **模式 A（`mode: "edit_existing"`，`starting_deck_rel` 填原稿）**：`slides[]` 仅列待改或追加页（页码从 1 起），每页写 `slide_number`、`edit_reason`、`source_anchors[]` 及下列任一修订方式：
  - **高阶页级修订**：写 `title`（自动适配原生或自由标题框）、`bullets[]`（免 `body_idx` 自动定位主正文框，支持等长/精简/增补并保样式）、`speaker_notes`（省略默认保留原讲稿）；
  - **外科级 `patches[]`（按 `shape_id` 定点改，支持同一框/格多步顺序替换）**：
    - `replace_text`（默认）：跨 run 替换 `old -> new`，保留局部粗体/超链接/动态域（支持组合图形内子框）；
    - `replace_paragraphs`：传完整 `old` 与 `\n` 分行 `new` 原位精简多段；
    - `replace_cell`：按 0 起算 `cell: [r, c]` 修改表格单元格；
    - `replace_image`：原框等比居中换图（裁切图显式加 `"reset_crop": true`）；
    - `update_chart_point`：柱/条/折线/饼/散点图单点更新（`series`, `category`/`x`, `old`, `new`），双同步 `<c:numCache>` 与内嵌 `.xlsx` 并写 `invertIfNegative=0`（整表重刷用页级 `chart` + `source_rel`）；
    - `update_chart_title` / `nudge_chart_label`：仅改图表/坐标轴标题或单点标签位移（`position`/`dx`/`dy`），内嵌 `.xlsx` 零改动。
  - **末尾补页**：设 `"action": "append"` 并连续编号；**无原稿新建**：设 `mode: "from_template"` + `template_rel`。

## 第 3 步：构建、像素差分与安全几何验收（`build`）

```bash
S=/skills/weekly-skill/scripts/ppt_engine.py
python3 -B "$S" build --spec /app/work/deck-spec.json --index /app/work/material-index.json \
  --case /input/case.json --input /input --work /app/work --output /app/output
python3 -B /app/output/verify_pptx_deck.py /app/output /input
```

1. **修订台账**：核查 `slide-diff-report.md`、`slide-diff-ledger.json`（全部 `reopened_match: true`、`workbook_verified: true`）与 `starting_deck_backup.pptx`。
2. **非阻断像素差分与自回退几何检查**：具备 LibreOffice 与 PyMuPDF 时输出 `/app/work/before_after_diff.png`、`/app/output/deck_contact_sheet.png`、`page-audit.json["render_diff_audit"]` 与 `pdf_geometry_summary`；若已改文本框在真 PDF 中出界或碰撞，自动对已改框执行 1 轮受限微调（未改页/未改框零触碰，未改善或生新碰撞即自动回退初稿）。
3. **契约验收**：核对 `output_contract` 文件名、`result.json["status"] == "completed"` 与 `verify_pptx_deck.py` 返回 `VERIFY PASS`（最小环境可加 `--no-preview`）。
