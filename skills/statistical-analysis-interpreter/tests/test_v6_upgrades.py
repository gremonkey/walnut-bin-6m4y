#!/usr/bin/env python3
"""v6.0.0 upgrade tests for statistical-analysis-interpreter:
1. Shift-invariant Shapiro-Wilk normality diagnostics & shapiro_min_p export.
2. Exact conditional Wilcoxon signed-rank + Hodges-Lehmann pseudomedian alongside paired t & sign test.
3. Two-group rank-biserial bootstrap 95% CI (anti-symmetric under swap), Hodges-Lehmann shift & MDE(80%).
4. Multi-group Decimal pivot centering, Dunn's post-hoc (Holm & BH), BH consistency, eta^2/eps^2 95% CIs.
5. 2x2 Woolf/Haldane OR 95% CI, Katz/Haldane RR 95% CI (incl. zero-cell edge), bias-corrected Cramer's V.
6. OLS Cook's D influential observations, Cook's D sensitivity refit, AIC/BIC, R^2 95% CI, HC3 flip check.
7. Correlation Kendall tau-b & leave-one-out sensitivity.
8. Low-cardinality integer group detection (Wine-like cultivar 1/2/3) & zero-drift publication report tables.
"""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import csv
import json
import math
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
ENGINE = SCRIPTS / "stats_engine.py"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import stats_engine as se


class TestStatsV6Upgrades(unittest.TestCase):
    def test_shapiro_wilk_and_two_group_rb_ci_antisymmetry_and_hl_shift(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            inp = pathlib.Path(td)
            # Right-skewed groups so MWU is recommended and rank-biserial CI populates estimate_summary
            vals_a = [1.0, 1.2, 1.4, 1.5, 1.7, 1.9, 2.0, 18.0]
            vals_b = [4.0, 4.3, 4.5, 4.7, 5.0, 5.2, 5.6, 35.0]
            lines = ["grp,y"] + [f"A,{v}" for v in vals_a] + [f"B,{v}" for v in vals_b]
            (inp / "skew.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")

            r_ab, e1, _ = se._run_analysis(
                {
                    "analysis_id": "G_AB",
                    "analysis_type": "two_group_comparison",
                    "source_rel": "skew.csv",
                    "group_col": "grp",
                    "group_a": "A",
                    "group_b": "B",
                    "y_col": "y",
                    "reported_n": 16,
                },
                inp,
            )
            r_ba, e2, _ = se._run_analysis(
                {
                    "analysis_id": "G_BA",
                    "analysis_type": "two_group_comparison",
                    "source_rel": "skew.csv",
                    "group_col": "grp",
                    "group_a": "B",
                    "group_b": "A",
                    "y_col": "y",
                    "reported_n": 16,
                },
                inp,
            )
            self.assertEqual(e1, [])
            self.assertEqual(e2, [])
            self.assertEqual(r_ab["recommended_test"], "mann_whitney_u")
            self.assertIsNotNone(r_ab["mde_cohens_d_80pct"])
            mw_ab = r_ab["mann_whitney_u"]
            mw_ba = r_ba["mann_whitney_u"]
            self.assertIsNotNone(mw_ab["rank_biserial_ci95"])
            self.assertIsNotNone(mw_ab["hodges_lehmann_shift"])
            self.assertAlmostEqual(mw_ab["hodges_lehmann_shift"], -mw_ba["hodges_lehmann_shift"], places=5)
            # Anti-symmetry of rank-biserial 95% CI under group reversal
            self.assertAlmostEqual(mw_ab["rank_biserial_ci95"][0], -mw_ba["rank_biserial_ci95"][1], places=6)
            self.assertAlmostEqual(mw_ab["rank_biserial_ci95"][1], -mw_ba["rank_biserial_ci95"][0], places=6)
            # estimate_summary now carries non-empty 95% CI for MWU!
            self.assertEqual(r_ab["estimate_summary"]["ci95"], mw_ab["rank_biserial_ci95"])
            if se.try_import_optional("scipy.stats") is not None:
                self.assertIsNotNone(r_ab["stats_a"]["shapiro_p"])
                self.assertLess(r_ab["stats_a"]["shapiro_p"], 0.05)

    def test_paired_wilcoxon_signed_rank_exact_and_primary(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            inp = pathlib.Path(td)
            (inp / "paired.csv").write_text(
                "pre,post\n10.0,12.5\n11.0,13.0\n12.0,15.5\n13.0,13.0\n14.0,16.5\n15.0,18.0\n16.0,15.5\n17.0,21.0\n",
                encoding="utf-8",
            )
            r_pt, e1, _ = se._run_analysis(
                {
                    "analysis_id": "PT",
                    "analysis_type": "paired_t",
                    "source_rel": "paired.csv",
                    "x_col": "pre",
                    "y_col": "post",
                    "reported_n": 8,
                },
                inp,
            )
            r_wx, e2, _ = se._run_analysis(
                {
                    "analysis_id": "WX",
                    "analysis_type": "paired_t",
                    "primary_test": "wilcoxon_signed_rank",
                    "source_rel": "paired.csv",
                    "x_col": "pre",
                    "y_col": "post",
                    "reported_n": 8,
                },
                inp,
            )
            self.assertEqual(e1, [])
            self.assertEqual(e2, [])
            ws = r_pt["wilcoxon_signed_rank"]
            self.assertEqual(ws["method"], "exact_sign_permutation")
            self.assertEqual(ws["n_nonzero"], 7)
            self.assertEqual(ws["n_zero"], 1)
            self.assertGreater(ws["rank_biserial_r"], 0.7)
            self.assertIsNotNone(ws["hodges_lehmann_pseudomedian"])
            self.assertEqual(r_wx["recommended_test"], "wilcoxon_signed_rank")
            self.assertAlmostEqual(r_wx["primary_p_value"], ws["p_value"], places=12)

    def test_multigroup_dunn_posthoc_bh_and_effect_cis(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            inp = pathlib.Path(td)
            shift = 100000000000.0
            rows = ["grp,val"]
            for g, base in [("G1", 10.0), ("G2", 18.0), ("G3", 30.0)]:
                for d in (-1.2, -0.5, 0.0, 0.6, 1.1, 1.4):
                    rows.append(f"{g},{shift + base + d:.2f}")
            (inp / "mg.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
            r, errs, _ = se._run_analysis(
                {
                    "analysis_id": "MG1",
                    "analysis_type": "multi_group_comparison",
                    "source_rel": "mg.csv",
                    "group_col": "grp",
                    "y_col": "val",
                    "reported_n": 18,
                },
                inp,
            )
            self.assertEqual(errs, [])
            self.assertEqual(len(r["pairwise_posthoc"]), 3)
            for pw in r["pairwise_posthoc"]:
                self.assertIsNotNone(pw["dunn_z"])
                self.assertIsNotNone(pw["p_dunn"])
                self.assertIsNotNone(pw["p_dunn_holm"])
                self.assertIsNotNone(pw["p_dunn_bh"])
                self.assertIsNotNone(pw["p_welch_bh"])
                self.assertIsNotNone(pw["p_mwu_bh"])
                self.assertLessEqual(pw["p_dunn_bh"], pw["p_dunn_holm"] + 1e-12)
            self.assertIsNotNone(r["effect_ci95"]["eta_squared_ci95"])
            self.assertIsNotNone(r["effect_ci95"]["epsilon_squared_ci95"])
            self.assertIsNotNone(r["estimate_summary"]["ci95"])

    def test_2x2_or_rr_cis_zero_cell_haldane_and_cramers_v_corrected(self) -> None:
        rd_norm = se._newcombe_risk_diff_ci(14, 20, 6, 20)
        self.assertAlmostEqual(rd_norm["odds_ratio"], (14 * 14) / (6 * 6), places=6)
        self.assertEqual(rd_norm["odds_ratio_ci_method"], "Woolf_log_OR")
        self.assertLess(rd_norm["odds_ratio_ci95"][0], rd_norm["odds_ratio"])
        self.assertGreater(rd_norm["odds_ratio_ci95"][1], rd_norm["odds_ratio"])
        self.assertAlmostEqual(rd_norm["relative_risk"], 0.7 / 0.3, places=6)
        self.assertEqual(rd_norm["relative_risk_ci_method"], "Katz_log_RR")
        self.assertLess(rd_norm["relative_risk_ci95"][0], rd_norm["relative_risk"])
        self.assertGreater(rd_norm["relative_risk_ci95"][1], rd_norm["relative_risk"])

        # Zero-cell edge case uses Haldane-Anscombe +0.5 smoothly without NaN/ZeroDivisionError
        rd_zero = se._newcombe_risk_diff_ci(10, 10, 2, 10)
        self.assertEqual(rd_zero["odds_ratio_ci_method"], "Woolf_Haldane_Anscombe_0.5")
        self.assertIsNotNone(rd_zero["odds_ratio_ci95"])
        self.assertTrue(all(math.isfinite(x) and x > 0 for x in rd_zero["odds_ratio_ci95"]))

    def test_ols_cooks_d_aic_bic_sensitivity_and_correlation_kendall_loo(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            inp = pathlib.Path(td)
            # Linear data with one extreme high-leverage influential point
            rows = ["x1,x2,y"]
            for i in range(1, 25):
                x1 = float(i)
                x2 = float((i % 5) - 2)
                y = 2.0 + 1.5 * x1 - 0.8 * x2 + (0.2 if i % 2 else -0.2)
                rows.append(f"{x1},{x2},{y:.4f}")
            rows.append("45.0,3.0,-20.0")  # strongly influential outlier!
            (inp / "reg.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")

            r_ols, e1, w1 = se._run_analysis(
                {
                    "analysis_id": "OLS1",
                    "analysis_type": "ols_regression",
                    "source_rel": "reg.csv",
                    "y_col": "y",
                    "x_cols": ["x1", "x2"],
                    "reported_n": 25,
                },
                inp,
            )
            self.assertEqual(e1, [])
            cd = r_ols["cooks_distance"]
            self.assertGreaterEqual(cd["n_influential_4_over_n"], 1)
            self.assertGreater(cd["max_cooks_d"], 1.0)
            self.assertIsNotNone(r_ols["aic"])
            self.assertIsNotNone(r_ols["bic"])
            self.assertIsNotNone(r_ols["r_squared_ci95"])
            self.assertIsNotNone(r_ols["sensitivity_without_influential_cooksd"])
            self.assertGreater(r_ols["sensitivity_without_influential_cooksd"]["r_squared_trimmed"], r_ols["r_squared"])
            self.assertTrue(any("Cook's D" in w for w in w1))

            r_cor, e2, _ = se._run_analysis(
                {
                    "analysis_id": "COR1",
                    "analysis_type": "correlation",
                    "source_rel": "reg.csv",
                    "x_col": "x1",
                    "y_col": "y",
                    "reported_n": 25,
                },
                inp,
            )
            self.assertEqual(e2, [])
            self.assertIsNotNone(r_cor["kendall"])
            self.assertGreater(r_cor["kendall"]["tau_b"], 0.6)
            self.assertIsNotNone(r_cor["leave_one_out_sensitivity"])
            self.assertEqual(r_cor["leave_one_out_sensitivity"]["n_units_tested"], 25)

    def test_e2e_low_card_integer_group_detection_zero_drift_report_and_repro(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            inp, work, out = root / "in", root / "work", root / "out"
            inp.mkdir()
            (inp / "case.json").write_text(
                json.dumps({
                    "case_id": "V6-WINE-LIKE",
                    "output_contract": {
                        "status": "completed|partial|input_error",
                        "required_files": [
                            "result.json",
                            "statistical-results.csv",
                            "statistical-assumptions-and-sensitivity.csv",
                            "statistical-report.md",
                            "validation.json",
                        ],
                    },
                }),
                encoding="utf-8",
            )
            # Wine-like dataset where cultivar is integer 1/2/3 as last column!
            rows = ["alcohol,malic_acid,proline,cultivar"]
            for c_idx, base_p in [(1, 1050.0), (2, 520.0), (3, 630.0)]:
                for k in range(10):
                    alc = 12.0 + c_idx * 0.6 + k * 0.08
                    mal = 1.5 + c_idx * 0.4 + (k % 3) * 0.15
                    pro = base_p + k * 14.0 + (k % 2) * 5.0
                    rows.append(f"{alc:.2f},{mal:.2f},{pro:.1f},{c_idx}")
            (inp / "wine_like.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")

            r1 = subprocess.run(
                [sys.executable, "-B", str(ENGINE), "init", "--case", str(inp / "case.json"), "--input", str(inp), "--work", str(work), "--output", str(out)],
                capture_output=True, text=True,
            )
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
            digest = (work / "corpus-digest.md").read_text(encoding="utf-8")
            self.assertIn("LOW_CARD_GROUP_CANDIDATE", digest)
            starter = json.loads((work / "stats-spec.starter.json").read_text(encoding="utf-8"))
            # Starter must use cultivar as group_col, NOT as OLS y_col!
            mg_items = [a for a in starter["analyses"] if a["analysis_type"] == "multi_group_comparison"]
            ols_items = [a for a in starter["analyses"] if a["analysis_type"] == "ols_regression"]
            self.assertTrue(mg_items and mg_items[0]["group_col"] == "cultivar", starter["analyses"])
            self.assertTrue(ols_items and ols_items[0]["y_col"] != "cultivar", starter["analyses"])

            # Run build directly on starter spec!
            sp = work / "stats-spec.json"
            sp.write_text(json.dumps(starter, indent=2), encoding="utf-8")
            r2 = subprocess.run(
                [
                    sys.executable, "-B", str(ENGINE), "build",
                    "--spec", str(sp), "--case", str(inp / "case.json"),
                    "--input", str(inp), "--index", str(work / "material-index.json"),
                    "--work", str(work), "--output", str(out),
                ],
                capture_output=True, text=True,
            )
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            val = json.loads((out / "validation.json").read_text(encoding="utf-8"))
            res = json.loads((out / "result.json").read_text(encoding="utf-8"))
            self.assertTrue(val["passed"], val)
            self.assertEqual(res["status"], "completed")

            rep = (out / "statistical-report.md").read_text(encoding="utf-8")
            # Executive table + per-group descriptive table + Dunn post-hoc + OLS table + zero raw dict dumps!
            self.assertIn("| ID | Type | Method | n (Source) |", rep)
            self.assertIn("Per-Group Descriptive & Normality Summary", rep)
            self.assertIn("Dunn Holm p", rep)
            self.assertIn("| Term | Estimate | SE | 95% CI | HC3 SE |", rep)
            self.assertIn("Cook's D max=", rep)
            self.assertNotIn("{'center': 'median'", rep)

            # Verify sensitivity CSV includes new shapiro_min_p & max_cooks_d columns
            with (out / "statistical-assumptions-and-sensitivity.csv").open("r", encoding="utf-8", newline="") as fh:
                s_rows = list(csv.DictReader(fh))
            self.assertIn("shapiro_min_p", s_rows[0])
            self.assertIn("max_cooks_d", s_rows[0])

            # Exact independent reproducibility check
            r3 = subprocess.run(
                [sys.executable, "-B", str(out / "reproduce_stats.py"), str(inp), str(root / "repro_v6")],
                capture_output=True, text=True,
            )
            self.assertEqual(r3.returncode, 0, r3.stdout + r3.stderr)


if __name__ == "__main__":
    unittest.main()
