---
name: slide-template-adapter
description: Native academic PPTX template migration and template-based deck builder with non-invasive 2D edge-band probing (zero perturbation on clean templates), card/group/theme-aware WCAG contrast adaptation, 4:3/16:9 narrow-canvas grouped pull-in, internal slide hyperlink rebinding, single-pass auto-reverting font micro-refit, signed-bar-safe native charts/workbooks, merged tables, cropped images, speaker notes, font-substitution audit, and PyMuPDF PDF geometry audit.
license: MIT
metadata:
  version: "6.0.0"
  compatibility: "Python 3.9+ with python-pptx, Pillow (optional PyMuPDF / LibreOffice)"
---

# 学术演示稿模板适配引擎（Slide Template Adapter v6.0）

> 预算护栏：**64 请求 / 900 秒 / 16,384 tokens**。两命令闭环：**模板与原稿盘点 (`init`) → 选定模式编排 (`deck-spec.json`) → 原生构建、页眉实测、单次安全微调与验收 (`build`)**；样例见 [assets/deck-spec-template.json](./assets/deck-spec-template.json)，字段字典见 [references/domain-rules.md](./references/domain-rules.md)。

## 核心原则
1. **零模板改写 + 干净占位框零扰动**：基于目标 `template.pptx` 真实母版、色板与版式创建，绝不改写模板 XML（保存后校验 `template_xml_changed == []`）；已在画布内且与页眉页脚无 2D 碰撞的原生占位框保持原始坐标零扰动；深浅背景翻色严格尊重形状自身底色、底层白色卡片/组合底框、背景图与母版 `txStyles` 继承，仅对真实低对比度（WCAG < 3.0）文字翻色并记入 `contrast_adaptations`。
2. **真 PDF 整行页眉页脚实测 + 窄画布成组收进**：具备 LibreOffice 与 PyMuPDF 时实测母版/版式溢出页眉页脚并按 2D 重叠预留安全带，成稿 PDF 逐页整行核验防子串误匹配；最小环境平滑回退 XML 测量，并对 4:3 ↔ 16:9 / 窄画布越界占位框成组收进。
3. **单次安全字号微调（不优即回退）**：初次导出后若实测标题/正文/表头越界且未在 `lock_size_ids` 锁定，最多 1 轮受限微调（保底：标题 `>= 16 pt`、正文 `>= 11 pt`、表头 `>= 9.5 pt`）；仅在溢出严格下降且零新碰撞时采纳，遇异常或不优自动回退初稿并记入 `warnings[]`。
4. **100% 原生保真 + 非阻断交付**：完整保留原生图表及内嵌 `.xlsx`、合并单元格表格、图片等比与裁剪、组合图形、跨页/外部超链接与全部讲稿；所有软审计（含字体替换与对比度）仅记入 `warnings[]`，有效成稿 `result.json["status"]` 始终为 `"completed"`。

## 第 1 步：盘点目标模板、原稿与材料（`init`）

```bash
S=/skills/weekly-skill/scripts/ppt_engine.py
python3 -B "$S" init --case /input/case.json --input /input --work /app/work --output /app/output
cp /app/work/deck-spec.starter.json /app/work/deck-spec.json
```

仅首次复制草稿。阅读 `/app/work/corpus-digest.md` 与 `/app/work/pptx-inventory.json`，核对目标模板 `masters[].layouts[].placeholders`（索引、`name`、占位符 `idx` 与边界）及源稿每页对象的整数 `shape_id`。

## 第 2 步：编排 `deck-spec.json`（双模式任选其一）
- **模式 A（原稿迁入目标模板：`starting_deck_rel` + `template_rel`）**：
  - **A1 零配置全册自动迁移（首选）**：设 `"mode": "from_template"` 与 `"slides": []`，自动匹配版式、对齐页数、执行非侵入式页眉避让与窄画布收进，并完整迁移原生对象、内部链接与讲稿。
  - **A2 显式版式/槽位映射**：按成稿顺序列出每个 `source_slide`（从 1 起），指定 `master_index`/`layout_index`/`layout_name`、可选 `lock_size_ids` 与 `slots: [{"shape_id": 3, "idx": 1}]`（空间不足可用归一化 `box: [l, t, w, h]`）；需保持整页相对比例时设 `"mode": "adapt_existing"`。
- **模式 B（无原稿，基于论文/数据套模板新建）**：省略 `starting_deck_rel`，设 `"mode": "from_template"` + `"template_rel"`，逐页填 `slide_number`、`layout_index`、`narrative_role`、`title`、`bullets`、`speaker_notes`、`source_anchors` 及可选媒体（`table`/`chart`/`image_rel`/`pdf_crop`）。

## 第 3 步：构建、实测微调与验收（`build`）

```bash
S=/skills/weekly-skill/scripts/ppt_engine.py
python3 -B "$S" build --spec /app/work/deck-spec.json --index /app/work/material-index.json \
  --case /input/case.json --input /input --work /app/work --output /app/output
python3 -B /app/output/verify_pptx_deck.py /app/output /input
```

1. **适配台账**：核查 `template-adaptation-audit.json`（`template_xml_changed == []`、`edge_band_probe`、`edge_text_verification`、`micro_refit`、`contrast_adaptations`、`font_substitution_audit`、`pdf_geometry_summary`）与 `slide-diff-ledger.json`（`reopened_verified: true`）。
2. **视觉目检与验证**：查看 `/app/work/before_after_diff.png` 与 `/app/output/deck_contact_sheet.png`，核对 `output_contract` 命名、`result.json["status"] == "completed"` 与 `VERIFY PASS`（最小环境可加 `--no-preview` / `--skip-preview`）。
