import csv
import json
import pathlib
import sqlite3
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

SKILL_DIR = pathlib.Path(__file__).resolve().parents[1]
ENGINE = SKILL_DIR / "scripts" / "viz_engine.py"
sys.path.insert(0, str(SKILL_DIR / "scripts"))
import viz_engine  # noqa: E402


def _run_engine(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", str(ENGINE), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class TestVisualizerV6Upgrades(unittest.TestCase):
    def _init_and_build(
        self,
        root: pathlib.Path,
        setup_fn,
        charts: list[dict],
    ) -> tuple[pathlib.Path, pathlib.Path, pathlib.Path]:
        inp, work, out = root / "in", root / "work", root / "out"
        inp.mkdir()
        work.mkdir()
        out.mkdir()
        setup_fn(inp)
        case_p = inp / "case.json"
        case_p.write_text(
            json.dumps({"case_id": "V6-VIZ-TEST", "output_contract": {}}),
            encoding="utf-8",
        )
        p1 = _run_engine("init", "--case", str(case_p), "--input", str(inp), "--work", str(work), "--output", str(out))
        self.assertEqual(p1.returncode, 0, p1.stdout + "\n" + p1.stderr)
        spec = {
            "case_id": "V6-VIZ-TEST",
            "status": "answered",
            "cleaning_rules": [{"rule_id": "V1", "policy": "Retain all rows; drop missing per axis."}],
            "charts": charts,
        }
        spec_p = work / "spec.json"
        spec_p.write_text(json.dumps(spec), encoding="utf-8")
        p2 = _run_engine(
            "build",
            "--case",
            str(case_p),
            "--input",
            str(inp),
            "--index",
            str(work / "material-index.json"),
            "--work",
            str(work),
            "--output",
            str(out),
            "--spec",
            str(spec_p),
        )
        self.assertEqual(p2.returncode, 0, p2.stdout + "\n" + p2.stderr)
        return inp, work, out

    def test_point_summary_n1_zero_dispersion_and_layout_audit(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)

            def _setup(inp: pathlib.Path) -> None:
                (inp / "data.csv").write_text(
                    "grp,val\n"
                    "ZeroDisp,10.0\n"
                    "ZeroDisp,10.0\n"
                    "ZeroDisp,10.0\n"
                    "SingleObs,15.5\n"
                    "NormalGrp,12.0\n"
                    "NormalGrp,14.0\n"
                    "NormalGrp,16.0\n"
                    "ZeroMeasured,0.0\n"
                    "ZeroMeasured,0.0\n",
                    encoding="utf-8",
                )

            _, _, out = self._init_and_build(
                root,
                _setup,
                [
                    {
                        "chart_id": "fig_pt",
                        "chart_type": "point_summary",
                        "source_rel": "data.csv",
                        "reported_n": 9,
                        "x_col": "grp",
                        "y_col": "val",
                        "error_mode": "t_ci95",
                        "title": "Long Bilingual Title 测试标题用于验证自动换行与画布防裁剪边缘零着墨审计",
                        "subtitle": "Student-t 95% CI with n=1 and zero-dispersion groups preserved",
                        "x_label": "Experimental Condition Group with Descriptive Units",
                        "y_label": "Measured Concentration Response (mg/L)",
                        "figure_caption": "Point summary showing mean and Student-t 95% CI.",
                    }
                ],
            )
            val = json.loads((out / "validation.json").read_text(encoding="utf-8"))
            self.assertEqual(val["engine_version"], "6.0.0")
            self.assertTrue(val["passed"])
            self.assertEqual(val["checks"]["layout_zero_clipping"], "PASS")
            self.assertTrue(val["layout_audit"]["all_passed"])
            self.assertEqual(val["layout_audit"]["total_border_ink_pixels"], 0)
            self.assertEqual(val["layout_audit"]["total_label_collisions"], 0)

            aud = json.loads((out / "data-provenance-audit.json").read_text(encoding="utf-8"))
            er = aud["chart_audits"][0]["export_result"]
            self.assertTrue(er["layout_audit"]["svg_valid"])
            ledger = {r["group"]: r for r in er["error_bar_ledger"]}
            self.assertEqual(ledger["SingleObs"]["state"], "one_observation")
            self.assertIsNone(ledger["SingleObs"]["err_low"])
            self.assertEqual(ledger["ZeroDisp"]["state"], "zero_dispersion")
            self.assertEqual(ledger["ZeroMeasured"]["mean"], 0.0)
            self.assertEqual(ledger["ZeroMeasured"]["n"], 2)
            self.assertEqual(ledger["NormalGrp"]["state"], "drawn")
            self.assertEqual(ledger["NormalGrp"]["error_mode"], "ci95")

            # Verify error_bar and layout_audit detail_kinds exported cleanly and plot_repro passes
            with (out / "figure_data_summary.csv").open(encoding="utf-8", newline="") as f:
                kinds = {r["detail_kind"] for r in csv.DictReader(f)}
            self.assertIn("error_bar", kinds)
            self.assertIn("layout_audit", kinds)

            repro = subprocess.run(
                [sys.executable, "-B", str(out / "plot_repro.py"), str(root / "in"), str(root / "repro")],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(repro.returncode, 0, repro.stdout + "\n" + repro.stderr)

    def test_sqlite_numeric_group_order_and_heatmap_pairwise_n_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)

            def _setup(inp: pathlib.Path) -> None:
                con = sqlite3.connect(inp / "wine.sqlite")
                con.execute("CREATE TABLE wine (cultivar REAL, a REAL, b REAL, c REAL, d REAL)")
                rows = [
                    (1.0, 10.0, 20.0, 5.0, 1.0),
                    (1.0, 12.0, 24.0, 5.0, 2.0),
                    (1.0, 14.0, 28.0, 5.0, None),
                    (2.0, 20.0, 40.0, 5.0, None),
                    (2.0, 22.0, 44.0, 5.0, None),
                    (2.0, 24.0, 48.0, 5.0, None),
                ]
                con.executemany("INSERT INTO wine VALUES (?, ?, ?, ?, ?)", rows)
                con.commit()
                con.close()

            _, work, out = self._init_and_build(
                root,
                _setup,
                [
                    {
                        "chart_id": "fig_bar",
                        "chart_type": "bar_with_error",
                        "source_rel": "wine.sqlite",
                        "table_name": "wine",
                        "reported_n": 6,
                        "x_col": "cultivar",
                        "y_col": "a",
                        # Integer strings "2", "1" must match SQLite REAL "2.0", "1.0"!
                        "group_order": ["2", "1"],
                        "error_bar_definition": "se",
                        "title": "Cultivar Comparison",
                        "x_label": "Cultivar",
                        "y_label": "Feature A",
                        "figure_caption": "Mean +/- SE across SQLite numeric groups.",
                    },
                    {
                        "chart_id": "fig_hm",
                        "chart_type": "heatmap_corr",
                        "source_rel": "wine.sqlite",
                        "table_name": "wine",
                        "reported_n": 6,
                        "columns": ["a", "b", "c", "d"],
                        "title": "Correlation Matrix with Sparse and Constant Columns",
                        "x_label": "Variable",
                        "y_label": "Variable",
                        "figure_caption": "Pairwise Pearson correlation matrix.",
                    },
                ],
            )
            # Verify init profiled integer-valued 'cultivar' into group_cols
            prof = json.loads((work / "data-profile.json").read_text(encoding="utf-8"))
            self.assertIn("cultivar", prof["profiles"][0]["roles"]["group_cols"])

            aud = json.loads((out / "data-provenance-audit.json").read_text(encoding="utf-8"))
            bar_er = aud["chart_audits"][0]["export_result"]
            self.assertEqual([d["group"] for d in bar_er["plot_data"]], ["2.0", "1.0"])
            self.assertTrue(bar_er["layout_audit"]["passed"])

            hm_er = aud["chart_audits"][1]["export_result"]
            ledger = hm_er["pairwise_n_ledger"]
            self.assertIn("c", ledger["constant_columns"])
            self.assertTrue(len(ledger["constant_variable_pairs"]) >= 2)
            self.assertTrue(len(ledger["insufficient_n_pairs"]) >= 3)
            self.assertTrue(hm_er["layout_audit"]["passed"])

            caps = (out / "figure-captions.md").read_text(encoding="utf-8")
            self.assertIn("insufficient_n", caps)
            self.assertIn("constant_variable", caps)


if __name__ == "__main__":
    unittest.main()
