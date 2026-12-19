# 学术演示稿修订操作细节（v6.0.0）

## 1. 局部编辑（`edit_existing`）

原稿每页用 `slide_number` 与 `edit_reason`（缺省自动填充）说明修订位置与目的。同一页的多项改动合并在同一条记录中，按 `patches` 顺序执行：
- **免 `body_idx` 页级 `title` / `bullets[]`**：直接写 `title` 自动适配原生标题或顶层自由标题框；直接写 `bullets[]` 自动定位主正文框（跳过页脚/日期/页码占位符，也可用 `body_shape_id`/`body_idx` 显式指定），支持等长替换、精简或增补条数并继承原有层级与字体样式。
- **跨格式改字 (`replace_text`)**：保留周围文字、加粗、颜色、超链接、动态页码域与手动换行；支持组合图形内子框；同一文本框/表格单元可连续施加多步补丁，回读时按逆序链严格校验每步中间态与终态一致。
- **多段精简 (`replace_paragraphs`)**：`old` 填该框完整原文，`new` 用 `\n` 分行，按原段落顺序保留层级格式。
- **原生表格单元格 (`replace_cell`)**：`cell: [row, col]` 从 0 起算（合并格选左上角）；如绑定 CSV 依据，可附 `source: {"source_rel", "key", "equals", "field"}` 做精确行核验。
- **原位换图 (`replace_image`)**：在旧图框内等比居中替换嵌入式未旋转位图；若原图带裁切需重取全图，显式加 `"reset_crop": true`。
- **原生图表 (`update_chart_point` / `update_chart_title` / `nudge_chart_label` / `chart`)**：
  - 单点外科更新 `{"shape_id": 6, "operation": "update_chart_point", "series": "Rate", "category": "A", "old": 83, "new": 85}`（支持柱/条/折线/面积/饼/XY散点图），同时更新 `<c:numCache>` 与内嵌 `.xlsx` 单元格并保持原数字格式与 `invertIfNegative=0`；
  - 图表/坐标轴标题更新 `update_chart_title` 与单点标签微调 `nudge_chart_label` 保持内嵌 `.xlsx` 零改动；
  - 整表重刷仍用页级 `chart` + `source_rel` + `expected_labels`；超固定轴限默认非阻断记入 `warnings[]`（除非设 `strict_axis: true`）。
- **跨对象旧数提示与讲稿/补页**：更新某对象数值后若同页其他未改对象或讲稿仍残留旧值，自动记录非阻断 `cross_object_warnings`；省略 `speaker_notes` 保留原页讲稿；末尾新增页使用 `"action": "append"` 并连续编号。

## 2. 依据锚定与软告警策略

输入文件使用相对 `/input` 的路径。`source_anchors` 每项包含 `source_rel`、`locator` 与 `quote`（Markdown 章节标题、纯文本 `L3-L5`、PDF `Page 4` + `page: 4`、PPTX `Slide 2` + `slide: 2`）。
- **默认模式（非 `--strict`）**：所有合法的结构化修订都会忠实执行，绝不因 `source_anchors` 缺失或措辞微调而丢弃页面修改；未核验的锚点记入 `validation.json["warnings"]` 与 `claim-source-map.json`（`anchor_status: "unverified_warning"`），健康成稿保持 `result.json["status"] == "completed"`。
- **严格模式（`--strict`）**：用于自动化测试与消融验证，将锚点、密度、过强声明等软告警提升为阻断错误。

## 3. 从材料与模板新建（`from_template`）

设置 `"mode": "from_template"` 与 `"template_rel"`（省略 `starting_deck_rel`），逐页给出 `slide_number`、`narrative_role`、`title`、`bullets`、`speaker_notes`、`source_anchors` 以及可选媒体（`image_rel`、`table`、`chart`、`pdf_crop` 四选一）。模板多版式时通过 `layout_index`、`body_idx`、`media_idx` 指定槽位。

## 4. 复查与 PyMuPDF PDF 几何审计

1. `result.json` 自动对齐 `output_contract` / `task.md` 指定的 `.pptx`/`.pdf` 命名及必需字段；自定义字段通过 `contract_fields` 注入。
2. 构建自动产出 `starting_deck_backup.pptx`、`slide-diff-ledger.json`、`slide-diff-report.md`、`page-audit.json` 与 `verify_pptx_deck.py`。
3. 容器具备 LibreOffice 与 PyMuPDF 时，自动输出 `/app/work/before_after_diff.png`、`/app/output/deck_contact_sheet.png`、`render_diff_audit`（核验未改页 0 像素变化并检测被遮挡隐形替换）及逐页 `pdf_geometry` 指标；若已改文本框在真 PDF 中出现溢出或碰撞，仅对已改文本对象执行 1 轮受限微调（标题 `>= 16 pt`、正文 `>= 12 pt`），未改页与未改对象零触碰，且未严格改善或生新碰撞即自动回退初稿。
4. 真实结构性错误（缺源文件、非法 `shape_id`、PPTX 损坏、母版或未改页 XML 漂移、契约必需文件缺失）才会阻断交付，失败试稿留存至 `/app/work/failed-draft/`。
