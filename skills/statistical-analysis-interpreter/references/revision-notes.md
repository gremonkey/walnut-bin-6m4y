# 本地修订说明

## 6.0.0

- **真 Shapiro-Wilk 正态性诊断**：在 `_moments()` 中引入平移不变 Shapiro-Wilk（$W, p$）与 Jarque-Bera 双重正态性检查，并在 `statistical-assumptions-and-sensitivity.csv` 增设 `shapiro_min_p` 列。
- **全检验家族效应量 95% CI 与双轨补全**：
  - 两组非参补齐 rank-biserial $r$ 分组自助法 95% CI、Hodges-Lehmann 移位与 80% 检验力 MDE 精度诊断；
  - 多组比较补齐精确 Decimal 枢轴中心化、**Dunn 混合秩事后检验**（含 Holm/BH 校正）、Welch/MWU BH 校正以及 $\eta^2$/$\varepsilon^2$ 自助法 95% CI；
  - 配对设计同步输出**精确条件 Wilcoxon 符号秩检验**（含 Hodges-Lehmann 伪中位数）与配对符号 Clopper-Pearson 区间；
  - 2×2 列联表同步输出 **Woolf/Haldane OR 95% CI**、**Katz/Haldane RR 95% CI**、Newcombe-Wilson RD 95% CI 与偏倚校正 Cramér's $V$；
  - 相关分析补齐 **Kendall $\tau_b$** 与 $n \le 200$ 留一敏感性审计；
  - OLS 回归补齐 **Cook's $D$ 强影响点诊断与非阻断剔除敏感性重拟合**、AIC/BIC、$R^2$ 95% CI 及古典/HC3 显著性翻转检测。
- **低基数整数分组识别与零漂移出版级报告**：`init` 自动识别 `class`/`cultivar` 等低基数整数分组候选列避免误作连续回归结局；`statistical-report.md` 全面升级为零漂移执行总表、分组描述统计与正态性表、事后多重比较表、OLS 系数/HC3/VIF 表与列联表，消除原始 Python 字典/17 位浮点输出。

## 5.0.0

- 在 2×2 列联与二分类比较（`categorical_chi2` / `binary_comparison` / `proportion_test`）上新增 Newcombe-Wilson 风险差 95% CI、OR 与双侧 Fisher 精确检验，保证组别反转反对称性。
- 新增 `paired_sign` 及 `paired_t` 伴生符号检验，同时输出原始配对数 $N$、非平局分母 `n_nonzero` 与精确 Clopper-Pearson Beta 95% CI。
- 在两样本 Welch $t$、配对 $t$、方差、矩统计、Mann-Whitney $U$ 与置换检验中引入共享精确 Decimal 枢轴中心化，免疫 $10^{11}$–$4\times 10^{15}$ 大常数平移。
- 新增 $n \le 200$ 非阻断逐单元/整对留一敏感性审计（方向反转、过零及可选 `practical_threshold` 跨越）。

## 4.1.1

- 将因果措辞（`CAUSAL_OVERCLAIM_RE`）与来源措辞（`OVERCLAIM_RE`）正则检查由致命 `errors` 转为 `warnings[]` 与 `uncertainty[]` 提示，避免因自然语言措辞误将完整统计交付降级为 `partial` 或 `FAIL`。
- 当至少一项主要分析成功估计且无硬故障时，次要不可估计分析记录于 `warnings[]` 与 `unavailable_analyses`，不再误触发 `partial`；缺失必交件、零有效分析或显式 `compare_snapshot` 失配仍诚实标 `partial`。
- 新增 `file_map` 与 `contract_fields`/`result_extra` 契约映射；升级 `SKILL.md` 内嵌前提检验决策树与最小可执行规格。

## 重复存储、效应区间与分母

每项可指定 compare_snapshot（source_rel、table_name、ignore_columns、numeric_columns）逐行核对第二份存储，保留重复次数。先查 explicit_snapshot_checks，再结合原始报告判断是否可合并。sensitivity_iqr 为 true 时列出按组保留数。两独立组报告分组重采样的 Hedges g 区间，任一组不足 5 例则说明原因。逐对 Welch 区间未校正，多重性调整仅用于相应 p 值。

## 3.4.0

声明 `compare_snapshot` 时，记录数相同仍须逐值、逐重复次数核对。若状态不是 `match`，保留报告并标记 `partial`。严格构建和独立验收都要求先消除差异。

## 3.4.1

副本初筛按列名对齐，区分高精度读数、含前导零的标识符、空串和数据库空值。重复记录按出现次数核对。
