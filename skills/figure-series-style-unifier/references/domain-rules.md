# G01 系列图素材复用与风格统一 — 领域规则、JSON 模板与生图锚定指南（v6.0）

## 1. CSS `<style>` 剥离内联、透明度乘算与色板锁规则
1. **完整 CSS 解析与剥离**：`harmonize()` 先解析全部 `<style>` 块（含 `:root` 自定义属性、`var(--x, fallback)`、元素/类/ID/属性选择器以及后代 `A B` 与直接子代 `A > B` 作用域），按 CSS 优先级内联至元素后移除旧 `<style>` 节点，杜绝旧类覆盖或 off-palette 杂色泄漏。
2. **多格式色值与透明度精确乘算**：支持 `#rgb`、`#rgba`、`#rrggbb`、`#rrggbbaa`、`rgb()`/`rgba()`（精确百分比四舍五入）、`hsl()`/`hsla()` 与完整 148 个标准 CSS/SVG 命名色。含嵌入式 alpha 的 `fill`/`stroke`/`stop-color` 会与既有 `fill-opacity`/`stroke-opacity`/`stop-opacity` 精确相乘（内联 `style` 优先于表现属性，且镜像回写表现属性以兼容各类光栅器；遇继承态无法解析的 opacity 时安全保留原色）；`<defs><marker>` 内部箭头自动与 `connector_color` 对齐，保留 `none`/`transparent`/`currentColor`/`url(...)`、`stroke-dasharray`、`viewBox` 与 `<g>` 变换。
3. **圆角与线宽锁**：当 `style_tokens` 声明 `corner_radius`（或 `node_corner_radius`）时仅统一已圆角节点的 `rx`/`ry`（不改动全画布背景矩形与 `<ellipse>` 几何）；`stroke_width` 与 `connector_width` 分别锁定普通描边与带箭头连接线。

## 2. 精确路径区分、多形态 `assets_map` 与原地替换保护
1. **SVG & 位图双类型精确区分**：即使素材与系列图在同目录或不同目录存在同名文件（如 `assets/series_a.svg` 与 `series_a.svg`），`init` 严格按 `assets_map_path` 相对路径与精确相对路径集合区分 `[SERIES]` 与 `[ASSET]`，拒绝对越界/绝对路径或重名 basename 做猜测；`assets_map.json` 兼容扁平字典、富对象字典、嵌套 `assets`/`assets_map`、列表数组（`stage_to_asset` 兼容字典/列表，`aliases`/`labels` 兼容字符串/列表）与 `required_counts`。
2. **原地替换保护层序、嵌套标签与连接线**：
   - `auto_bind_assets: true` 支持中英文 `_slug_key` 匹配（`id`/`data-object`/`class`/`stage_to_asset` 及组内 `<text>` 与嵌套标签 `<g>` 回退），多对象共用别名时自动标为歧义并交由显式 `stage_to_asset` 决断。
   - 显式 `asset_bindings` / `replace_asset` 支持 SVG（`<symbol>`/`<use>` 或内联）与 PNG/JPG（先验头 + `PIL.Image.verify()` + 重开加载，以 data-URI 原地嵌入），严格在父节点原索引插入，完整保留宿主 `transform`/`clip-path`/`opacity`/`mask`、直接 `<text>`、嵌套标签 `<g>` 与带箭头连接线，并验证零重复 `#id` 与零新增断裂 `url(#...)` 引用。

## 3. Path B / Path C JSON 规格模板
### Path B — `compose_figures`（锁定配置编排新 SVG）
```json
{
  "compose_figures": [
    {
      "id": "series_c",
      "title": "Lab workflow: integrated assay",
      "caption": "Series C — composed from locked assets",
      "layout": {"type": "row", "canvas": [1100, 640], "connect_sequence": true, "margin": 80, "gap": 90},
      "objects": [
        {"id": "sample_tube", "asset": "sample_tube", "label": "Sample Tube", "count": 1},
        {"id": "incubator", "asset": "incubator", "label": "Incubator"},
        {"id": "plate_reader", "asset": "plate_reader", "label": "Microplate reader"}
      ],
      "edges": [{"from": "sample_tube", "to": "incubator"}, {"from": "incubator", "to": "plate_reader", "dashed": false}],
      "output_svg": "figures/series_c.svg",
      "output_png": "figures/series_c.png"
    }
  ]
}
```

### Path C — `external_figures` 与可选位图自检（`raster_checks`）
```json
{
  "external_figures": [
    {
      "id": "series_c",
      "generated_svg": "/app/work/generated/series_c.svg",
      "generated_image": "/app/work/generated/series_c.png",
      "source_image": "/input/series_c.png",
      "boxes": [[80, 120, 420, 260]],
      "protected_boxes": [[460, 120, 620, 260]]
    }
  ],
  "raster_checks": {
    "panel.png": {
      "size": [1536, 1024],
      "regions": [{"name": "module_a", "box": [120, 200, 480, 460], "min_ink": 0.01}],
      "arrows": [{"box": [490, 310, 610, 360], "direction": "right", "threshold": 100}]
    }
  }
}
```

## 4. 生图模型锚点锁定提示词模板（Path C）
处理位图系列或无法仅靠 `compose_figures` 表达的必选新图时，查看 `/app/work/image_model_requests.json`，先锁定 Panel 1 锚点图，再携带 `--ref`（Panel 1 锚点图 + 案例指定全部素材图）调用 `environment/resources.yaml` 声明的平台生图模型：

```text
Generate/unify Figure <figure_id> in a unified scientific figure series matching the attached Style Anchor
(Panel 1) and reusing the exact supplied icon assets (<asset_list>).

Locked Series Style Rules (MUST stay 100% consistent across all figures):
- Visual style: clean scientific vector diagram, consistent stroke weight (<stroke_width>) & corner radius (<corner_radius>)
- Canvas & background: target <W>x<H>, uniform solid background <background>
- Color palette: <role=hex swatches from style_config.json>
- Typography: <font_family>, crisp readable labels, zero overlap or border clipping (>= 4% margin)
- Shared object icons: keep identical shape, color, and proportions for <assets_to_reuse>

Exact Scientific Content to Preserve (DO NOT alter counts, order, directions, numbers, or units):
- Stages/Nodes (exact count & order): <...>
- Arrows & flow directions: <A -> B -> C>
- Exact labels & units: <...>

Negative Constraints:
- No off-palette gradients, 3D bevels, drop shadows, or extra decorative icons
- No invented labels, missing objects, reversed arrows, or altered numeric units
```

## 5. 科学符号不变量与渲染降级链
1. **逐标签不变量**：`panel_check()` 核查每个 `<text>` 的数值、科学计数法、比较符（`<=`/`>=`/`≤`/`≥`/`±`）、反应箭头（`→`/`⇌`）、上下标、单位大小写（`mW`≠`MW`、`mg`≠`Mg`）及 `protected_by_file` 整词片段。
2. **原子渲染链**：SVG→PNG 先校验 XML/ID 完整，经临时文件按 `rsvg-convert`（含 `<marker>`/`<pattern>`/`<mask>` 时优先）→ `cairosvg` → `pymupdf` → `inkscape` 依次回退，通过 PNG 头与 `PIL.Image.verify()`+重开加载后再原子替换目标；无任何光栅化依赖时仅记软告警，绝不阻断 SVG 交付。
