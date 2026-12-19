---
name: statistical-analysis-interpreter
description: >-
  Deterministic scientific statistical analysis & interpretation engine for
  CSV/TSV/JSON and read-only SQLite inputs. Runs Shapiro-Wilk/Levene/BP/VIF/Cook's D
  assumption diagnostics, shift-invariant parametric & non-parametric dual-track
  tests (Welch/MWU+Hodges-Lehmann, Welch-ANOVA/KW+Dunn/Holm/BH, paired t/Wilcoxon/
  Clopper-Pearson sign, OLS+HC3+AIC/BIC, 2x2 Fisher+Newcombe RD+OR/RR 95pct CIs,
  Pearson/Spearman/Kendall), IQR & LOO sensitivity, and zero-drift report tables.
license: MIT
metadata:
  version: "6.0.0"
  compatibility: "Python 3.9+ standard library with sqlite3; optional NumPy and SciPy"
---

# 科研统计分析与结果解读引擎（v6.0.0）

先将工单拆解为可验证的统计问题，明确**独立观测单位**、主要结局、对照方向、研究设计（随机实验 vs 观察性/汇总快照）及低基数整数分组列（如 `class`/`cultivar`），将每条结论绑定至可复现 `analysis_id` 与真实分母。

## 一、标准 3 步闭环（`init` → 填写规格 → `build` → `verify`）

保持 `/input` 与程序目录只读（预算 64 req / 900s）：
```bash
SKILL_DIR="${SKILL_DIR:-/skills/weekly-skill}"
INPUT="${INPUT:-/input}"; CASE="${CASE:-$INPUT/case.json}"
WORK="${WORK:-/app/work}"; OUT="${OUT:-/app/output}"
ENGINE="$SKILL_DIR/scripts/stats_engine.py"; SPEC="$WORK/stats-spec.json"
python3 -B "$ENGINE" init --case "$CASE" --input "$INPUT" --work "$WORK" --output "$OUT"
cp "$WORK/stats-spec.starter.json" "$SPEC"
```
精读 `$CASE`（锁定 `case_id`、`output_contract.required_files`/`required_fields` 与 `status` 枚举）、`$WORK/corpus-digest.md`、`$WORK/data-profile.json` 与 `$WORK/inputs-inventory.csv`，确认表名、行数、精确重复数、缺失码、单位与 `LOW_CARD_GROUP_CANDIDATE`。

## 二、前提检验决策树与双轨统计规范

1. **两组比较（`two_group_comparison`）**：Shapiro-Wilk + Levene 诊断；共享精确 Decimal 枢轴中心化（平移不变），双报 **Welch $t$**（Hedges' $g$ 自助法 95% CI、MDE 精度诊断）与精确 DP **Mann-Whitney $U$**（rank-biserial $r$ 自助法 95% CI + Hodges-Lehmann 移位 + 置换检验 + IQR/LOO 敏感性）。
2. **多组比较（`multi_group_comparison`）**：双报 **One-way/Welch ANOVA**（$\eta^2$/$\omega^2$ + 自助法 95% CI）与 **Kruskal-Wallis**（$\varepsilon^2$ + 自助法 95% CI），自动输出 **Welch + Dunn 混合秩 + MWU** 两两事后（同步 Holm 与 BH 校正）。
3. **配对前后测（`paired_t` / `paired_sign`）**：宽表 `x_col`/`y_col` 或长表 `pair_id`/`condition_col`/`before_level`/`after_level`；精确 Decimal 差分，三轨同报配对 $t$、**精确条件 Wilcoxon 符号秩（含 Hodges-Lehmann 伪中位数）**与**配对符号检验**（原始 $N$、非平局 `n_nonzero`、Clopper-Pearson Beta 95% CI）。
4. **列联与二分类（`categorical_chi2` / `binary_comparison` / `proportion_test`）**：2×2 自动 Fisher 精确检验，输出 **Newcombe-Wilson RD 95% CI**、**Woolf/Haldane OR 95% CI**、**Katz RR 95% CI** 及原始/偏倚校正 Cramér's $V$（组别反转精确反号）。
5. **相关与回归（`correlation` / `ols_regression`）**：相关三报 Pearson $r$（Fisher $z$ CI）、Spearman $\rho$（自助法 CI）与 **Kendall $\tau_b$** + LOO 敏感性；OLS 报 $R^2$ 95% CI、adj-$R^2$、AIC/BIC、SE、**HC3 稳健 SE/CI/p（标显著性翻转）**、VIF、Breusch-Pagan、残差 Shapiro-Wilk 及 **Cook's $D$ 强影响点诊断与剔除敏感性重拟合**。
6. **多重校正与稳健边界**：按 `family_id` 统一计算 **Holm (`p_value_holm`)** 与 **BH (`p_value_bh`)**；有领域门槛填 `practical_threshold`；$n \le 200$ 自动非阻断留一敏感性审计。

## 三、最小可执行规格（`$SPEC`）

```json
{
  "case_id": "<exact case_id from case.json>",
  "study_design": "observational_dataset",
  "dataset_provenance_notes": "Source snapshot scope, observation unit, and measurement window.",
  "cleaning_rules": [{"rule_id": "R1", "target": "data.csv", "policy": "Complete-case per analysis; retain measured rows with IQR, Cook's D, and LOO sensitivity."}],
  "analyses": [
    {"analysis_id": "D1", "analysis_type": "descriptive", "source_rel": "data.csv", "y_col": "value", "group_col": "group", "reported_n": 24, "units": {"value": "MPa"}},
    {"analysis_id": "G1", "analysis_type": "two_group_comparison", "source_rel": "data.csv", "group_col": "group", "group_a": "A", "group_b": "B", "y_col": "value", "primary_test": "auto", "family_id": "primary", "sensitivity_iqr": true, "reported_n": 24},
    {"analysis_id": "M1", "analysis_type": "ols_regression", "source_rel": "data.csv", "x_cols": ["dose"], "y_col": "value", "family_id": "primary", "reported_n": 24}
  ],
  "interpretations": [{"claim_id": "CL1", "analysis_id": "G1", "conclusion": "{computed_summary}", "assumptions_and_limits": "Observational association; review confounders and sensitivity."}],
  "exceptions": [], "contract_fields": {}, "file_map": {}
}
```
SQLite 补 `"table_name"`；自定义缺失码填 `"missing_tokens_by_column"`；二分类指定 `"group_a"`/`"group_b"`/`"event_level"`；副本对账填 `"compare_snapshot"`。详见 [assets/stats-spec-template.json](assets/stats-spec-template.json) 与 [references/domain-rules.md](references/domain-rules.md)。

## 四、构建与独立终验（`build` + `verify`）

```bash
python3 -B "$ENGINE" build --case "$CASE" --input "$INPUT" --work "$WORK" --output "$OUT" \
  --spec "$SPEC" --index "$WORK/material-index.json"
python3 -B "$OUT/verify_delivery.py" --input-dir "$INPUT" --with-domain --report "$WORK/delivery-review.json"
```
- **契约与零漂移验收**：`result.json` 自动锁定 `case_id` 与 `status` 枚举，自定义字段/文件走 `contract_fields`/`result_extra`/`file_map`；因果/来源提示、局部不可估计次要分析、Cook's D 与 LOO 波动仅入 `warnings[]` 不误降 `partial`。核对 `validation.json`（`passed=true`）、`statistical-results.csv`、`statistical-assumptions-and-sensitivity.csv` 与含分组描述表/事后表/系数表的零漂移 `statistical-report.md`。
