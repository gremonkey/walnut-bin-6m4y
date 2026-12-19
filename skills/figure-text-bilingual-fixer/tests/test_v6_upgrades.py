#!/usr/bin/env python3
"""v6.0.0 regression & adversarial tests for figure-text-bilingual-fixer (G04):
- Atomic scientific-unit wrapping (100 μm, 25 ± 0.5 °C, 5.0 × 10⁻³ mol L⁻¹, p < 0.05, 95% CI, n = 12)
- Strict bilingual line order (zh-en / en-zh) and unedited keep-label zero-drift protection
- Edge-clip auto-fit guard, median auto-bg sampling, vertical rotate_degrees, and single-font symbol fallback
- Median border-ring tone-match in feather_composite, real protected_drift + SSIM/MAE, 3x audit sheet,
  custom contract image path, terms.csv fallback, strict zero-drift enforcement, and /app/output hygiene
"""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import contextlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

SKILL_DIR = Path(__file__).resolve().parent.parent
ENGINE = SKILL_DIR / "scripts" / "label_fix_guard.py"
sys.path.insert(0, str(SKILL_DIR / "scripts"))
import label_fix_guard as guard
import typeset as ts


def _pick_test_font() -> str:
    disc = ts.discover_fonts()
    cand = disc.get("recommended_latin") or disc.get("recommended_cjk")
    if cand and cand.get("path"):
        return str(cand["path"])
    return "DejaVuSans.ttf"


class _CharDraw:
    def textlength(self, s: str, font=None) -> float:
        return float(len(s))


class TestBilingualFixerV6Upgrades(unittest.TestCase):
    def test_atomic_scientific_unit_wrapping(self) -> None:
        d = _CharDraw()
        self.assertEqual(ts.layout(d, None, "Scale 100 μm", 8), "Scale\n100 μm")
        self.assertEqual(ts.layout(d, None, "Bar (100 μm)", 9), "Bar\n(100 μm)")
        self.assertEqual(ts.layout(d, None, "Temp 25 ± 0.5 °C", 12), "Temp\n25 ± 0.5 °C")
        self.assertEqual(ts.layout(d, None, "Diff p < 0.05", 9), "Diff\np < 0.05")
        self.assertEqual(ts.layout(d, None, "Stat 95% CI", 7), "Stat\n95% CI")
        self.assertEqual(ts.layout(d, None, "Size n = 12", 7), "Size\nn = 12")
        self.assertEqual(ts.layout(d, None, "Conc 5.0 × 10⁻³ mol L⁻¹", 19), "Conc\n5.0 × 10⁻³ mol L⁻¹")
        self.assertEqual(ts.layout(d, None, "Curr 10 mA cm⁻²", 11), "Curr\n10 mA cm⁻²")

    def test_strict_bilingual_line_order_and_unedited_keep_protection(self) -> None:
        # zh-en & en-zh ordering
        spec_ze = ts.ordered_spec({
            "requested_language_mode": "zh-en",
            "labels": [{"label_id": "L1", "original_text": "Signal", "expected_text": "信号"}],
        })
        self.assertEqual(spec_ze["requested_language_mode"], "bilingual")
        self.assertEqual(spec_ze["bilingual_order"], "zh-en")
        self.assertEqual(spec_ze["labels"][0]["display_text"], "信号\nSignal")

        spec_ez = ts.ordered_spec({
            "requested_language_mode": "bilingual",
            "bilingual_order": "en-zh",
            "labels": [{"label_id": "L1", "original_text": "Signal", "expected_text": "信号"}],
        })
        self.assertEqual(spec_ez["labels"][0]["display_text"], "Signal\n信号")

        # Reversed display_text must raise ValueError
        with self.assertRaises(ValueError):
            ts.ordered_spec({
                "requested_language_mode": "bilingual",
                "bilingual_order": "en-zh",
                "labels": [{"label_id": "L1", "original_text": "Signal", "expected_text": "信号", "display_text": "信号\nSignal"}],
            })

        # Unedited keep label must preserve original_text verbatim
        ts.check_language({"original_text": "Control", "expected_text": "Control", "action": "keep"}, "en")
        with self.assertRaises(ValueError):
            ts.check_language({"original_text": "Control", "expected_text": "Edited", "action": "keep"}, "en")

    @unittest.skipUnless(HAS_PIL, "Pillow required")
    def test_edge_clip_autofit_auto_bg_vertical_rotate_and_symbol_fallback(self) -> None:
        # Single-font symbol fallback when cmap lacks U+2212 / U+00B5
        txt_fb, fb_list = ts._apply_single_font_symbol_fallback("−5 µm", {ord(c) for c in "-5 μm"})
        self.assertEqual(txt_fb, "-5 μm")
        self.assertEqual(len(fb_list), 2)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "orig.png"
            # Tinted light-cream background (#F4F0E8)
            im = Image.new("RGB", (360, 260), (244, 240, 232))
            d = ImageDraw.Draw(im)
            d.text((30, 30), "OLD_X", fill=(20, 20, 20))
            d.text((250, 120), "KEEP_ME", fill=(20, 20, 20))
            im.save(src)

            font_path = _pick_test_font()
            spec = {
                "font_file": font_path,
                "requested_language_mode": "en",
                "min_px": 10,
                "max_px": 36,
                "padding": 2,
                "labels": [
                    {
                        "label_id": "L_AUTO_BG",
                        "original_text": "OLD_X",
                        "expected_text": "Concentration (mM)",
                        "box": [15, 15, 200, 75],
                        "background": "auto",
                    },
                    {
                        "label_id": "L_VERT",
                        "original_text": "Y",
                        "expected_text": "Flux (mW)",
                        "box": [20, 90, 70, 240],
                        "background": "auto",
                        "rotate_degrees": 90,
                    },
                    {
                        "label_id": "L_KEEP",
                        "original_text": "KEEP_ME",
                        "expected_text": "KEEP_ME",
                        "action": "keep",
                        "box": [240, 110, 340, 150],
                    },
                ],
            }
            dst = root / "out.png"
            res = ts.compose(src, spec, dst)
            self.assertEqual(len(res["edit_boxes"]), 2)
            # Edge-clip auto-fit keeps ink strictly inside padded patch bounds
            r0 = res["regions"][0]
            self.assertFalse(r0["edge_clipped"])
            self.assertGreater(r0["local_ink_box"][0], 0)
            self.assertGreater(r0["local_ink_box"][1], 0)
            # Vertical rotated region transformed local_ink_box validly
            r1 = res["regions"][1]
            self.assertEqual(r1["rotate_degrees"], 90)
            self.assertEqual(len(r1["local_ink_box"]), 4)
            # Keep label had ZERO pixel drift
            self.assertEqual(guard.inspect_png(src, dst, res["edit_boxes"], protected_boxes=[[240, 110, 340, 150]])["protected_changed_pixels"], 0)
            # Overlapping edit box with keep-label box must fail
            bad_spec = dict(spec, labels=[
                dict(spec["labels"][0], box=[230, 105, 350, 160]),
                spec["labels"][2],
            ])
            with self.assertRaises(ValueError):
                ts.compose(src, bad_spec, root / "bad.png")

    @unittest.skipUnless(HAS_PIL, "Pillow required")
    def test_median_tone_match_3x_audit_hygiene_terms_csv_and_zero_drift_gate(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            inp, work, out = root / "in", root / "work", root / "out"
            inp.mkdir(); work.mkdir(); out.mkdir()

            # Build original with pure white canvas, a dark curve touching the top-left of box 1, and a kept label
            orig = Image.new("RGB", (520, 220), (255, 255, 255))
            d = ImageDraw.Draw(orig)
            d.line((20, 50, 190, 50), fill=(0, 0, 0), width=2)  # touches edit box rim!
            d.text((55, 75), "MAPs", fill=(15, 23, 42))
            d.text((350, 80), "Control", fill=(15, 23, 42))
            orig.save(inp / "original.png")

            # Model edit: global +5 drift + text fix inside box 1 + slightly shifted dark border pixels
            ed = orig.point(lambda v: max(0, v - 5))
            de = ImageDraw.Draw(ed)
            de.rectangle([30, 55, 185, 125], fill=(250, 250, 250))
            de.text((55, 75), "MMPs", fill=(15, 23, 42))
            ed.save(work / "model_edited.png")

            # Custom output_contract image path + terms.csv fallback
            case_obj = {
                "case_id": "G04_V6_E2E",
                "output_contract": {
                    "required_files": [
                        {"path": "corrected_figure.png", "required": True},
                        {"path": "label_verification.json", "required": True},
                        {"path": "label_verification.md", "required": True},
                    ],
                    "required_fields": ["case_id", "status", "output_image", "non_target_fidelity"],
                },
            }
            (inp / "case.json").write_text(json.dumps(case_obj), encoding="utf-8")
            (inp / "terms.csv").write_text("source,target\nMAPs,MMPs\n", encoding="utf-8")
            (inp / "task.md").write_text("请仅修正英文错字 MAPs 为 MMPs，保持英文版本。", encoding="utf-8")

            r_init = subprocess.run(
                [sys.executable, "-B", str(ENGINE), "init", "--case", str(inp / "case.json"), "--input", str(inp), "--work", str(work), "--output", str(out)],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r_init.returncode, 0, r_init.stdout + r_init.stderr)
            mat = json.loads((work / "material-index.json").read_text(encoding="utf-8"))
            self.assertEqual(mat["terms_count"], 1)
            self.assertEqual(mat["contract_targets"]["images"], ["corrected_figure.png"])

            spec = {
                "case_id": "G04_V6_E2E",
                "edit_mode": "model_composite",
                "composite_report": "composite_report.json",  # underscore twin tolerance!
                "requested_language_mode": "en",
                "font_rules_followed": True,
                "non_target_graphics_preserved": True,
                "labels": [
                    {"label_id": "LBL01", "original_text": "MAPs", "expected_text": "MMPs", "box": [25, 50, 190, 130], "verified_in_figure": True},
                    {"label_id": "LBL02", "original_text": "Control", "expected_text": "Control", "action": "keep", "box": [340, 70, 440, 115], "verified_in_figure": True},
                ],
            }
            sp = work / "labels-spec.json"
            sp.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")

            r_comp = subprocess.run(
                [
                    sys.executable, "-B", str(ENGINE), "guard-composite",
                    "--source", str(inp / "original.png"),
                    "--edited", str(work / "model_edited.png"),
                    "--spec", str(sp),
                    "--output", str(out / "corrected_figure.png"),
                    "--work", str(work),
                    "--feather", "3",
                    "--tone-match",
                ],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r_comp.returncode, 0, r_comp.stdout + r_comp.stderr)
            self.assertTrue((work / "composite-report.json").is_file())
            self.assertTrue((work / "composite_report.json").is_file())
            crep = json.loads((work / "composite_report.json").read_text(encoding="utf-8"))
            self.assertEqual(crep["after_outside_changed_pixels"], 0)
            self.assertEqual(crep["after_outside_ssim"], 1.0)
            self.assertTrue(crep["protected_drift"]["zero_drift"])
            # Median tone-match restores pure white interior without gray halo from top rim line
            with Image.open(out / "corrected_figure.png") as final_im:
                px_bg = final_im.convert("RGB").getpixel((170, 110))
                self.assertGreaterEqual(min(px_bg), 253)

            # Plant stray draft & wrong-language copy in /app/output to test hygiene auto-clean
            orig.save(out / "model_edited.png")
            orig.save(out / "figure_zh.png")

            r_build = subprocess.run(
                [sys.executable, "-B", str(ENGINE), "build", "--spec", str(sp), "--case", str(inp / "case.json"), "--input", str(inp), "--work", str(work), "--output", str(out), "--strict"],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r_build.returncode, 0, r_build.stdout + r_build.stderr)
            self.assertFalse((out / "model_edited.png").exists())
            self.assertFalse((out / "figure_zh.png").exists())
            self.assertTrue((out / "label_verification.json").is_file())
            self.assertTrue((out / "label_verification.md").is_file())
            res_obj = json.loads((out / "result.json").read_text(encoding="utf-8"))
            self.assertEqual(res_obj["status"], "completed")
            self.assertEqual(res_obj["output_image"], "corrected_figure.png")
            self.assertEqual(res_obj["non_target_fidelity"]["outside_changed_pixels"], 0)
            lc = json.loads((out / "labels_check.json").read_text(encoding="utf-8"))
            self.assertEqual(lc["audit_sheet"]["crop_zoom_max"], 3.0)

            rv = subprocess.run([sys.executable, "-B", str(out / "verify_labels_fix.py"), str(out)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(rv.returncode, 0, rv.stdout + rv.stderr)

            # Hard zero-drift regression guard: mutating 1 pixel inside kept label MUST fail strict build
            with Image.open(out / "corrected_figure.png") as tam_im:
                tam = tam_im.convert("RGB")
                tam.putpixel((360, 90), (255, 0, 0))
                tam.save(out / "corrected_figure.png")
            r_fail = subprocess.run(
                [sys.executable, "-B", str(ENGINE), "build", "--spec", str(sp), "--case", str(inp / "case.json"), "--input", str(inp), "--work", str(work), "--output", str(out), "--strict"],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertNotEqual(r_fail.returncode, 0)
            val = json.loads((out / "validation.json").read_text(encoding="utf-8"))
            self.assertFalse(val["passed"])
            self.assertTrue(any("outside_target_region_changed" in e or "unedited_keep_label_changed" in e for e in val["errors"]))


if __name__ == "__main__":
    unittest.main()
