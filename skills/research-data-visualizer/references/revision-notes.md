# 本地修订说明

## 6.0.0

- 完整保留 `v4.0.0` 全部核心功能（`paired` 前后测图、ISO 日期真实间距轴、双因子实测零与 >36 组合缺口追踪、WCAG 逐格对比度 `_cell_ink`、`correlation-cells.csv`、中英双语图注与 `figure-descriptions.md`、`plot_repro.py` 确定性重算），并融合以下关键升级：
  - **字形边界防裁剪与边缘像素审计（`layout_audit`）**：新增 CJK 感知标题/副标题/坐标轴自动换行、动态画布扩展及渲染后 300-DPI PNG 边缘零着墨/文本碰撞/SVG `viewBox` 审计，写入 `validation.json`、`data-provenance-audit.json` 与 `figure_data_summary.csv`。
  - **显式误差账本与 `point_summary` 图型**：新增 `_resolve_error_mode`（兼容 `error_bar`/`error_mode` 别名）与 `_compute_error_summary`（SD/SE/Student-t 95% CI/IQR 端点账本 `error_bar_ledger`，安全标记 `n=1` 与 `zero_dispersion`），并新增非零基线 `point_summary` 图型。
  - **SQLite 数值分组等价与相关矩阵配对账本**：`_resolve_group_order` 兼容 `"1"` ↔ `"1.0"` 等 SQLite REAL/INT 等价标签；`_profile_rows` 自动识别低基数整数分组码（如 UCI Wine `class`/`cultivar`）；`heatmap_corr` 新增 `pairwise_n_ledger`（区分 `insufficient_n` 与 `constant_variable`）并消除 Matplotlib `cmap.set_bad` 弃用告警。
- 精简 `SKILL.md` 至 ~61 行，降低高负荷可视化任务上下文开销。

## 4.0.0

- 修复 `validation.json` 未显式写入 `passed` 导致任意软告警在 `core_guardrails` 中被误判为 `partial` 与 `verify_delivery.py` 失败的缺陷；软告警留存 `warnings[]`，仅在零图件成功渲染、缺失必交件或契约校验失败时标记 `partial`。
- 新增 `file_map` 与 `contract_fields`/`result_extra` 契约映射能力；升级 `SKILL.md` 为含最小工作规格与编码铁律的清晰执行剧本。

## 热图与导出复算

相关热图的完整矩阵保存在 correlation-cells.csv。检查有效配对数和空值原因，原始摘要仍只列一次无序变量对。逐格使用实际色阶的 sRGB 颜色核对文字对比度。通过 accessibility-audit.json 查原图尺寸与 DPI，在工作目录按 preview_sheets 打开每张模拟预览，按任务要求交付预览。重画同时复算两张数据表。

## 3.4.0

查 `correlation-cells.csv` 的有效配对数和状态。常数列与不足三个完整配对分别标注，空格不填零。对每张图另查分辨率、色阶下的文字对比度及模拟预览。

## 3.4.1

双因子柱形图分别标出未观测组合和没有有效值的组合。实测零仍计入样本，核对绘图数据中的 empty_cell 与图注。

## 3.4.2

双因子柱形图超过 36 个组合且存在缺测时，图注会说明缺口数，并引导读者查 `figure_data_summary.csv` 中的 `detail_kind=empty_cell`。图中空白不能直接读作实测零。36 个组合以内仍逐格标注 NA。
