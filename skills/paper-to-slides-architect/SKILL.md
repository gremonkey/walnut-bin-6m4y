---
name: paper-to-slides-architect
description: Non-blocking evidence-grounded academic slide deck engine from research papers (PDF/MD/DOCX/CSV) with compound-unit quantity audit, executive KPI strips, 2-column layouts, signed-bar-safe native CSV charts, proportional tables, rotation-aware same-column PDF crops, structured speaker notes, PyMuPDF geometry & bar-orientation audit, auto-reverting fixfit, and verified PPTX/PDF/contact-sheet delivery.
license: MIT
metadata:
  version: "6.0.0"
  compatibility: "Python 3.9+ with python-pptx, Pillow (optional PyMuPDF / LibreOffice)"
---

# 论文转学术 PPT 引擎（Paper-to-Slides Architect v6.0）

> 预算护栏：**64 请求 / 900 秒 / 16,384 tokens**。两命令闭环：**盘点 (`init`) → 循证编排 (`deck-spec.json`) → 非阻断构建与验收 (`build`)**；样例见 [assets/deck-spec-template.json](./assets/deck-spec-template.json)，字段字典见 [references/domain-rules.md](./references/domain-rules.md)。

## 核心规范
1. **单页一主张 + 高信噪比**：每页 1 句 Action Title、建议 `<= 6` 条要点（`<= 140` 英文词 / `<= 280` 汉字），善用顶部 `kpi_cards` 摘要条与 `"关键词: 结论"` 自动加粗引导词，严禁把论文段落粘成文字墙。
2. **复合单位与逐字溯源**：每页附 `source_anchors[]`（指向真实物理页/节/行逐字原文）；完整保留带空格、比较符、正负号与指数的复合单位（`mA cm⁻²`、`1.5 × 10⁻³ mol L⁻¹`、`<0.50 mg/L`、`-10.50 mV`）与置信区间（`95% CI [lo, hi]`），防分子截断与指数误读，严禁捏造数据或占位图。
3. **控时、非复读讲稿与边界**：3 分钟以上按 `usable_seconds = duration * 60 - 60` 分配 `seconds`；讲稿重衔接、读图指引与局限（勿照念要点），并记 `omitted_items` 与 `>= 2` 条 `backup_qa`（混杂因素 + 外推边界）。
4. **母版隔离与非阻断落盘**：逐页异常相互隔离绝不清空母版；复合单位、CI/讲稿、PDF 几何与负值柱向提示均入 `warnings[]` 自纠，绝不将有效成稿降级为 `partial`。

## 第 1 步：盘点论文、数据表、原图与模板（`init`）

```bash
S=/skills/weekly-skill/scripts/ppt_engine.py
python3 -B "$S" init --case /input/case.json --input /input --work /app/work --output /app/output
cp /app/work/deck-spec.starter.json /app/work/deck-spec.json
```

仅首次复制草稿（勿覆盖已有修订）。阅读 `/app/work/corpus-digest.md`、`/app/work/pptx-inventory.json`（含旋转页兼容且同栏图注匹配的 `pdf_figure_candidates`）与 `case.json` 的 `output_contract`（明确听众、时长、页数、模板路径及输出文件名）。

## 第 2 步：编排 `deck-spec.json`
- **叙事骨架**：标题与核心结论 → 痛点与缺口 → 方法设计 → 核心定量证据 → 消融/机理 → 局限与展望；有模板时设 `mode: "from_template"` + `template_rel`，保留 `layout_index` 与母版色板。
- **媒体四选一（每页至多一种）**：
  - 顶部 `kpi_cards`（最多 4 张）+ 双栏 `media_side: "left" | "right"`，自动避让页眉与来源脚注；
  - `chart`：绑定 CSV/TSV 生成原生柱/条/折线图与内嵌 `.xlsx`（自动写 `<c:invertIfNegative val="0"/>` 与 `<c:crosses val="autoZero"/>` 并核验 `<c:numCache>` 一致性，易串数处加 `chart.evidence`）；
  - `table`：`{"headers":[...],"rows":[...]}` 或 `{"source_rel":"...csv"}`，严格比例列宽与主题色斑马纹；
  - `image_rel` / `pdf_crop`：绑定 `/input/` 真图或 PDF 视觉坐标裁片（支持旋转页，配 `caption` 与同页锚点，等比不拉伸）；或纯逻辑页（要点 + `kpi_cards`）。
- **讲稿与问答**：`speaker_notes` 支持字符串或 `{"transition","emphasis","backup"}`；同步填 `omitted_items`、`backup_qa` 与 `contract_fields`。

## 第 3 步：非阻断构建、安全 `fixfit` 与验收（`build`）

```bash
S=/skills/weekly-skill/scripts/ppt_engine.py
python3 -B "$S" build --spec /app/work/deck-spec.json --index /app/work/material-index.json \
  --case /input/case.json --input /input --work /app/work --output /app/output
python3 -B /app/output/verify_pptx_deck.py /app/output /input
```

- **非阻断落盘与自纠**：默认模式始终产出 `.pptx`、真 PDF、逐页 PNG、`deck_contact_sheet.png`、`evidence-map.md/.csv`、`claim-source-map.json`（含 `quantity_audit`）、`page-audit.json`（含 `pdf_geometry_summary` 与 `chart_orientation`）、`speaker-notes.md` 与 `result.json`（退出码 `0`）；异常打印 `BUILD NEEDS_FIX` 与 `[FIX]` 清单。
- **不优即回退 `fixfit`**：若 PyMuPDF 检出正文出界，最多 2 轮微调正文（保护 `idx == 0` 标题、页脚/页码与母版字号，正文保底 `>= 13 pt`），未减溢出或生新碰撞/异常即自动回退初稿。
- **验收**：处理 `[FIX]` 并目检 `/app/output/deck_contact_sheet.png`，重跑至 `BUILD PASS`（最多 2 轮），确认 `output_contract` 文件名、`result.json["status"] == "completed"` 与 `VERIFY PASS`（最小环境可加 `--no-preview`）。
