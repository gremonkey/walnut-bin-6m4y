---
name: figure-series-style-unifier
description: Unify scientific figure series with shared reusable SVG/raster assets, locked palette/typography/strokes/corner-radii, and canonical terminology (G01). Lightweight 2-script engine covering Path A SVG restyling (CSS <style> strip/inline, exact opacity compositing, full 148 CSS colors, full-path disambiguation, in-place SVG/raster replacement preserving z-order, transforms, nested labels/connectors & #id/url(#...) refs, <symbol>/<use> + CJK/EN label_ancestor + required_counts), Path B editable SVG composition, and Path C anchor-locked image-model backfill with pre-write validation, inherit-config, and swatch contact-sheet QA.
license: MIT
metadata:
  version: "6.0.0"
  compatibility: "Python 3.9+ with Pillow (optional cairosvg / pymupdf / rsvg-convert / inkscape)"
---

# 科研绘图｜G01 系列图素材复用与风格统一（v6.0）

> 预算：**64 请求 / 900 秒 / 16,384 tokens**。双脚本引擎（`series_style_engine.py` + `core_guardrails.py`）三步闭环：**盘点锁规 (`init`/`inherit-config`) → 三路径统一 (`Path A/B/C`) → 联图终检交付 (`build`+`verify`)**；JSON 样例与生图模板见 [references/domain-rules.md](references/domain-rules.md)。

## 4 条硬红线
1. **科学内容零篡改**：完整保留对象数量、阶段顺序、布局朝向、箭头方向/虚实、数值、单位大小写（`mW`≠`MW`、`mg`≠`Mg`）、比较符与上下标。
2. **素材与样式真复用**：同类对象跨图复用给定素材（`<symbol>`/`<use>` 或原地嵌入光栅）与同一锁定配置（`style_tokens`/`color_remapping`/`term_replacements`/`assets_map`），禁粗绘替代；新增/替换图沿用同一锚点与配置。
3. **零旧样式残留与写前校验**：剥离内联旧 `<style>`（`:root`/`var()`/`rgba()`/`hsla()`/`#rgba`/全量 CSS 命名色及精确透明度乘算）；写前原子校验 SVG XML/ID 引用与 PNG/JPG 完整度，坏输入绝不覆盖目标。
4. **契约对齐与如实交付**：扁平/嵌套路径与 `result.json` 顶层字段严格对齐 `output_contract`；交付真实图稿与可复用配置，不虚报生图调用。

## 第 1 步：盘点素材与锁定配置（`init` / `inherit-config`）

```bash
SKILL_DIR="${SKILL_DIR:-/skills/weekly-skill}"
python3 -B "$SKILL_DIR/scripts/series_style_engine.py" init \
  --case /input/case.json --input /input --work /app/work --output /app/output
cp /app/work/series-spec.starter.json /app/work/series-spec.json
```

仅首次复制 starter（勿覆盖后续编辑，保留 `assets_map_path`）。阅读 `/app/work/corpus-digest.md`（按精确相对路径区分 SVG/位图 `[SERIES]` 与 `[ASSET]`，汇集 `resources.yaml`、`style.json`、`assets_map.json`、`terms.csv`、`off_palette` 与 `missing_required_figures`）。增量新增/替换若已有 `style_config.json` 与 `asset_mapping.json`，先不可变继承：

```bash
python3 -B "$SKILL_DIR/scripts/series_style_engine.py" inherit-config \
  --style /input/style_config.json --mapping /input/asset_mapping.json \
  --out-style /app/work/style_config.json --out-mapping /app/work/asset_mapping.json \
  --spec /app/work/series-spec.json
```

## 第 2 步：按材质选路径写入 `/app/work/series-spec.json`

- **Path A — 现有 SVG 原地统一**：填 `target_svgs`（排除素材）、`style_tokens`（锁 `font_family`/`palette`/`stroke_width`/`connector_color`/`corner_radius`/`background`）、`color_remapping`、`term_replacements`（幂等）与 `protected_by_file`。`auto_bind_assets: true` 按中英 `id`/`class`/`data-object`/`stage_to_asset` 及 `<text>`/嵌套标签 `<g>` 自动注入 `<symbol>`+`<use>` 并核验 `required_counts`（共用别名用 `stage_to_asset` 显式指定）。显式槽位用 `asset_bindings`/`replace_asset`（支持 SVG 与 PNG/JPG），原位插入并保留宿主 `transform`/`clip-path`/`opacity`/`mask`、嵌套标签与箭头连接线。
- **Path B — 锁定配置编排新 SVG (`compose_figures`)**：可由给定素材与节点关系表达的缺失新图，按 `references/domain-rules.md` 填 `compose_figures`（支持 `row`/`column`/`grid`、`count`、`edges`）。
- **Path C — 位图系列 / 缺失图锚点锁生图 (`external_figures`)**：纯位图系列（`init` 即生成）或缺失契约图（首次 `build` 后生成）查看 `/app/work/image_model_requests.json` 与 `resources.yaml`。先锁定 **Panel 1 锚点图**，其余各图及新增/替换图每次**同传 Panel 1 锚点图 + 案例指定全部素材图**，成图存至 `/app/work/generated/` 后登记 `external_figures`（优先 `generated_svg`，位图填 `generated_image`，免哈希；可选 `boxes`/`protected_boxes` 触发仅告警不变性审计）。

## 第 3 步：构建交付与联图色卡终检（`build` + `verify`）

```bash
python3 -B "$SKILL_DIR/scripts/series_style_engine.py" build \
  --spec /app/work/series-spec.json --case /input/case.json \
  --input /input --work /app/work --output /app/output
python3 -B /app/output/verify_series_style.py /app/output
```

打开 `/app/work/series_contact_sheet.png`（顶部色卡条 + 全系列缩略图）目视终检：
- [ ] **契约产物齐全**：系列图（SVG/PNG）路径对齐契约，产出 `style_config.json`、`asset_mapping.json`、`series-style-guide.md`、`panel-audit.csv`、`label-changes.csv` 与 `result.json`。
- [ ] **样式/素材零漂移**：`consistency_audit` 确认 `uniform_font_family == true`、`remaining_style_blocks == []`、`off_palette_colors_by_panel == {}`、`remaining_source_terms == {}`、`asset_count_audit.passed == true`（位图核验宽高比、底色差、色板对齐与 2px 裁切）。
- [ ] **科学保真无损**：对象数、阶段顺序、箭头方向与数值单位 100% 保留；单图偏差仅定点返修（最多 2 轮）后重跑至 `BUILD PASS`，回复简明汇总改动、配置与交付路径。
