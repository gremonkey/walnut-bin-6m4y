# 科研图稿文字修正与中英双语排字工作流（G04）

[English README](README.md) · [参赛提交说明](SUBMISSION.md) · [运行入口 SKILL.md](SKILL.md)

本 Skill（`figure-text-bilingual-fixer`）的核心设计目标是：**以合同真值表驱动局部文字修复，并把改动严格限制在声明框内**。本 Skill 面向科研示意图与数据图稿的局部文字修订任务：严格遵循输入给出的替换真值与语言要求，完成单语纠错或中英双语排字，同时确保面板、坐标轴、箭头和数据标记零误改。

## 核心设计思路

通用图像生成工具在科研图文字修订场景下，常出现上/下标退化（如 `m⁻² s⁻¹` 变成 `m-2 s-1`）、删漏限定词、误将纯英文图翻译为中文，或重绘整图导致箭头与数据点位移。本 Skill 将该流程收束为五个可复核步骤：

1. **合同盘点**：通过 `scripts/g04.py brief` 读取真实 `/input/case.json`、`task.md` 与 `output_contract`，锁定必交文件名、画布尺寸与语言版本。
2. **真值建模**：在 `/app/work/label_plan.json` 中固化每个目标区域的旧文本、精确 `expected`（双语含 `expected_zh`/`expected_en`）、原图像素 `bbox`、换行计划与非目标保护清单。
3. **局部编辑**：运行时具备图像编辑模型时优先走“**模型仅擦旧字与修补背景 → `g04.py render` 确定性精确排字**”混合路线；无图像编辑工具时在安全背景框内执行确定性排字并如实披露限制。
4. **看图复核**：逐张检查渲染后的最终图稿，按 `output_id:region_id` 主键如实填写 `label_checks.json` 与 `result.json`。
5. **独立审计**：执行 `scripts/g04.py audit`，校核必交文件、必填字段、精确字符一致性、双语完整性、图像格式与声明框外像素变化率。

## 文件与模块分工

| 组件 | 职责 | 边界与保障 |
|---|---|---|
| `SKILL.md` | 运行时主入口与执行剧本 | 明确真实输入最高优先级、五条硬规则、提示词骨架、异常矩阵与预算节奏 |
| `scripts/g04.py` | 实用命令行工具 | 提供 `brief / init-plan / wrap / grid / render / audit` 六个子命令 |
| `scripts/g04_common.py` | 零依赖标准库核心 | 合同保守探测、中英宽度模型、数字单位禁断行与语义字符比对 |
| `references/TYPOGRAPHY_RULES.md` | 科学排版与符号规范 | 化学式、负指数单位、希腊字母/微符号、双语字号层级与缺字策略 |
| `references/IMAGE_EDIT_PLAYBOOK.md` | 生图/改图操作手册 | 局部掩膜、擦字/直改提示词、工具台账与验收恢复机制 |
| `references/OUTPUT_AND_AUDIT.md` | 交付契约与审计说明 | 计划、核对、结果文件字段定义及框外像素审计边界 |
| `resources/typography_policy.json` | 机器可读默认策略 | 仅作兜底默认值，绝不覆盖真实案例合同 |
| `scripts/selftest.py` | 离线自编夹具测试 | 本地验证单语/双语渲染与正反例审计，不冒充官方隐藏案例 |

## 依赖与调用方式

`brief`、`init-plan`、`wrap` 及纯结构合同审计仅依赖 Python 3.10+ 标准库；可选扩展依赖如下：

- **Pillow (`>=10`)**：执行 `grid`、`render` 与框外像素差统计时必需；
- **fontTools (`>=4.40`)**：可选，用于基于 Unicode cmap 的逐字形精准回退；
- **Matplotlib (`>=3.7`)**：可选，系统字体受限时提供内置 DejaVu Sans 科学符号回退。

标准运行时命令示例：

```bash
export SKILL_DIR=/skills/weekly-skill
export PYTHONDONTWRITEBYTECODE=1

python3 -B "$SKILL_DIR/scripts/g04.py" brief --input /input --work /app/work
python3 -B "$SKILL_DIR/scripts/g04.py" init-plan --input /input --work /app/work

python3 -B "$SKILL_DIR/scripts/g04.py" render \
  --plan /app/work/label_plan.json --output-id <id> \
  --base /app/work/clean_base_<id>.png --out /app/output/<合同文件名>.png \
  --report /app/work/render_<id>.json

python3 -B "$SKILL_DIR/scripts/g04.py" audit \
  --input /input --output /app/output --work /app/work \
  --report /app/work/audit_report.json
```

## 离线自测验证情况

可通过 `python3 -B scripts/selftest.py` 复跑离线回归（加 `--evidence-dir <外部目录>` 可保留渲染图与报告）：

- 已在本地 Python 3.14 + Pillow 12 + fontTools 离线环境下完成 1500×1000 三面板自编夹具回归，**13 / 13** 项断言全部通过；
- 纯英文输出：7 / 7 标签逐字符一致，`1500×1000` 画布未变，目标框外像素变化 **0**（最大 RGB 差 `0`）；
- 中英双语输出：7 / 7 双语标签完整渲染，画布未变，目标框外像素变化 **0**（最大 RGB 差 `0`）；
- 正例审计通过（`ok=true`），故意移除必交文件的反例按预期触发拦截（`exit=1`）。

说明：离线自测仅验证自编合成夹具上的确定性排版与合同审计闭环，不等同于官方隐藏案例成绩；模型辅助擦字/改图路径将在实际配备图像编辑工具的运行时按实调用并记账，绝不伪造调用记录。

许可证见 [LICENSE.txt](LICENSE.txt)。
