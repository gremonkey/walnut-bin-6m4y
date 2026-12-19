#!/usr/bin/env python3
"""v6.0.0 regression & adversarial tests for paper-to-slides-architect:
1. Compound-unit quantity audit (truncation, sign flip, comparator drop, exponents, non-blocking).
2. Signed-bar native CSV chart invertIfNegative=0, autoZero, and workbook/XML parity.
3. Rotated-page PDF figure discovery & clip_pdf + two-column same-column caption matching.
4. Safe fixfit auto-revert on non-improvement/regression + graceful no-LibreOffice/no-PyMuPDF fallback.
5. Exact floor-preserving proportional column width normalization.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import contextlib
import hashlib
import io
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch

SKILL_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "scripts"))

import evidence
import native_deck as nd
import ppt_engine as engine

try:
    from PIL import Image, ImageDraw
    from pptx import Presentation
    from pptx.util import Inches
    HAS_PPTX = True
except ImportError:
    HAS_PPTX = False


def _make_multicolor_png(w: int = 180, h: int = 100) -> bytes:
    im = Image.new("RGB", (w, h), (255, 255, 255))
    draw = ImageDraw.Draw(im)
    draw.rectangle([8, 8, w - 8, h - 8], fill=(30, 90, 175))
    draw.line([0, 0, w, h], fill=(220, 45, 45), width=6)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


class TestV6PaperToSlidesUpgrades(unittest.TestCase):
    def test_compound_unit_quantity_audit_and_exponent_hygiene(self) -> None:
        # Exponents like cm⁻² and 10⁻³ must stay attached to their quantities, never standalone claims.
        qs = evidence.quantities("Current 350 ± 12 mA cm⁻² at 1.5 × 10⁻³ mol L⁻¹ and -10.50 mV (<0.50 mg/L)")
        nums = [n for n, _ in qs]
        self.assertIn("350", nums)
        self.assertIn("12", nums)
        self.assertIn("1.5e-3", nums)
        self.assertIn("-10.50", nums)
        self.assertIn("0.50", nums)
        self.assertNotIn("-2", nums)
        self.assertNotIn("-1", nums)
        self.assertEqual(dict(qs)["350"], "mA cm⁻²")
        self.assertEqual(dict(qs)["12"], "mA cm⁻²")

        spans = [
            {
                "source": "paper.md",
                "locator": "Results",
                "quote": "Catalyst reaches 350 mA cm⁻² at -10.50 mV with <0.50 mg/L leaching.",
                "context": "Catalyst reaches 350 mA cm⁻² at -10.50 mV with <0.50 mg/L leaching.",
            }
        ]
        bad_slide = {
            "slide_number": 3,
            "title": "Catalyst hits 350 mA at 10.50 mV",
            "bullets": ["Residual leaching measured at 0.50 mg/L."],
            "speaker_notes": "Highlight current density and stability.",
        }
        qa = evidence.audit_slide_quantities(bad_slide, spans)
        adv_joined = "\n".join(qa["advisories"])
        self.assertIn("compound unit truncated", adv_joined)
        self.assertIn("sign mismatch", adv_joined)
        self.assertIn("comparator mismatch", adv_joined)

        good_slide = {
            "slide_number": 3,
            "title": "Catalyst hits 350 mA cm⁻² at -10.50 mV",
            "bullets": ["Residual leaching remains <0.50 mg/L."],
            "speaker_notes": "Highlight current density and stability.",
        }
        qa_good = evidence.audit_slide_quantities(good_slide, spans)
        self.assertEqual(qa_good["advisories"], [])

    @unittest.skipUnless(HAS_PPTX, "python-pptx/Pillow required")
    def test_signed_bar_chart_invert_zero_and_workbook_xml_parity(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "delta.csv").write_text(
                "Catalyst,Shift_mV\nBare_Cu,-14.5\nCu_Ag,22.8\nCu_Au,-6.2\n",
                encoding="utf-8",
            )
            prs = Presentation()
            sl = prs.slides.add_slide(prs.slide_layouts[5])
            cfg = {
                "source_rel": "delta.csv",
                "category": "Catalyst",
                "series": ["Shift_mV"],
                "kind": "column",
                "axis_title": "Shift (mV)",
            }
            gf = nd.add_chart(sl, (Inches(1), Inches(1.5), Inches(7), Inches(4.5)), root, cfg)
            expected = evidence.chart_rows(root, cfg)
            parity = nd.verify_chart_workbook_and_xml_parity(gf, expected_rows=expected)
            self.assertTrue(parity["is_bar_or_column"])
            self.assertTrue(parity["invert_if_negative_zero"], parity)
            self.assertTrue(parity["val_axis_auto_zero"], parity)
            self.assertTrue(parity["workbook_xml_parity"], parity)
            self.assertEqual(parity["points_checked"], 3)
            self.assertEqual(parity["mismatches"], [])

            # All-negative series sets maximum_scale=0 cleanly
            (root / "all_neg.csv").write_text("Site,Bias\nA,-12.0\nB,-4.5\n", encoding="utf-8")
            sl2 = prs.slides.add_slide(prs.slide_layouts[5])
            cfg2 = {"source_rel": "all_neg.csv", "category": "Site", "series": ["Bias"], "kind": "bar"}
            gf2 = nd.add_chart(sl2, (Inches(1), Inches(1.5), Inches(7), Inches(4.5)), root, cfg2)
            p2 = nd.verify_chart_workbook_and_xml_parity(gf2, expected_rows=evidence.chart_rows(root, cfg2))
            self.assertTrue(p2["invert_if_negative_zero"])
            self.assertTrue(p2["workbook_xml_parity"])

    def test_rotated_pdf_figure_discovery_clip_and_same_column_captions(self) -> None:
        pm = nd._load_pymupdf()
        if pm is None or not HAS_PPTX:
            self.skipTest("PyMuPDF and Pillow required")
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            png = _make_multicolor_png()

            # 1. Two-column upright PDF: opposite-column caption is vertically closer than own caption!
            doc = pm.open()
            pg = doc.new_page(width=600, height=800)
            # Left column figure (x=40..240, y=100..220) with its caption at y=270
            pg.insert_image(pm.Rect(40, 100, 240, 220), stream=png)
            pg.insert_text((42, 282), "Figure 1. Left column selectivity plot.", fontsize=10)
            # Right column caption right at y=228 (ONLY 8pt below left figure y1, but in right column!)
            pg.insert_image(pm.Rect(330, 100, 530, 220), stream=png)
            pg.insert_text((332, 232), "Figure 2. Right column durability curve.", fontsize=10)

            # 2. Rotated landscape page (rotation=90) with figure and caption
            pg2 = doc.new_page(width=595, height=842)
            pg2.insert_image(pm.Rect(60, 120, 280, 240), stream=png)
            pg2.insert_text((60, 260), "Figure 3. Rotated landscape TEM image.", fontsize=11)
            pg2.set_rotation(90)

            pdf_path = root / "paper.pdf"
            doc.save(str(pdf_path))
            doc.close()

            figs = engine._discover_pdf_figures(pdf_path, "paper.pdf")
            p1_figs = sorted([f for f in figs if f["page"] == 1], key=lambda x: x["rect_pt"][0])
            self.assertEqual(len(p1_figs), 2, p1_figs)
            self.assertIn("Figure 1", p1_figs[0]["nearby_caption"])
            self.assertIn("Figure 2", p1_figs[1]["nearby_caption"])

            p2_figs = [f for f in figs if f["page"] == 2]
            self.assertEqual(len(p2_figs), 1, p2_figs)
            self.assertEqual(p2_figs[0].get("rotation"), 90)
            self.assertIn("Figure 3", p2_figs[0]["nearby_caption"])

            # clip_pdf MUST succeed on rotated page using discovered visual rect_pt!
            cropped_bytes = nd.clip_pdf(
                root,
                {"source_rel": "paper.pdf", "page": 2, "rect_pt": p2_figs[0]["rect_pt"]},
            )
            with Image.open(io.BytesIO(cropped_bytes)) as im_out:
                self.assertGreater(im_out.width, 50)
                self.assertGreater(im_out.height, 50)

    @unittest.skipUnless(HAS_PPTX, "python-pptx required")
    def test_fixfit_auto_revert_and_no_libreoffice_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            inp, work, out = root / "in", root / "work", root / "out"
            inp.mkdir()
            (inp / "paper.md").write_text(
                "# Study\nCu-Ag achieved 88.4 ± 0.8% C2+ FE at 350 mA cm⁻².\n",
                encoding="utf-8",
            )
            (inp / "case.json").write_text(
                json.dumps({"case_id": "V6-FALLBACK", "output_contract": {"required_files": ["result.json"]}}),
                encoding="utf-8",
            )
            with contextlib.redirect_stdout(io.StringIO()):
                rc_init = engine.main([
                    "init", "--case", str(inp / "case.json"),
                    "--input", str(inp), "--work", str(work), "--output", str(out),
                ])
            self.assertEqual(rc_init, 0)

            spec = {
                "case_id": "V6-FALLBACK",
                "mode": "from_template",
                "deck_title": "Cu-Ag Tandem Study",
                "slide_count_target": 1,
                "slides": [
                    {
                        "slide_number": 1,
                        "narrative_role": "findings",
                        "title": "Cu-Ag reaches 88.4 ± 0.8% C2+ FE",
                        "bullets": ["Operates at 350 mA cm⁻² in alkaline flow cell."],
                        "speaker_notes": "Walk through selectivity gain and test scope.",
                        "source_anchors": [
                            {
                                "source_rel": "paper.md",
                                "locator": "Study",
                                "quote": "Cu-Ag achieved 88.4 ± 0.8% C2+ FE at 350 mA cm⁻².",
                            }
                        ],
                    }
                ],
            }
            sp = work / "deck-spec.json"
            sp.write_text(json.dumps(spec), encoding="utf-8")

            # 1. No-LibreOffice & No-PyMuPDF minimal fallback MUST succeed cleanly!
            with (
                patch.object(engine, "_find_soffice", return_value=None),
                patch.object(nd, "_load_pymupdf", return_value=None),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                rc_min = engine.main([
                    "build", "--spec", str(sp), "--index", str(work / "material-index.json"),
                    "--case", str(inp / "case.json"), "--input", str(inp),
                    "--work", str(work), "--output", str(out),
                ])
            self.assertEqual(rc_min, 0)
            res = json.loads((out / "result.json").read_text(encoding="utf-8"))
            self.assertEqual(res["status"], "completed")
            self.assertTrue((out / res["primary_pptx"]).is_file())

            # 2. Fixfit auto-revert when re-audit shows no overflow reduction -> keeps exact pre-fixfit PPTX!
            out2 = root / "out2"
            fake_pdf = out2 / "academic-presentation.pdf"
            call_count = {"n": 0}

            def fake_render(pptx_p, odir, skip=False):
                fake_pdf.parent.mkdir(parents=True, exist_ok=True)
                fake_pdf.write_bytes(b"%PDF-1.4\n%%EOF\n")
                return {"pdf_rendered": True, "pdf_file": fake_pdf.name, "png_previews": [], "status": "pdf_rendered"}

            def fake_audit(pptx_p, sp_obj, idir, prev):
                call_count["n"] += 1
                # Always report same persistent overflow -> fixfit pass 1 MUST revert!
                return {
                    "issues": ["p1: text extends beyond the PDF page"],
                    "pages": [{"page": 1, "pdf_geometry": {"available": True, "clipped_body_text_count": 2, "text_overlaps": [], "text_image_overlaps": []}}],
                    "pdf_geometry_warnings": [],
                    "pdf_geometry_summary": {"available": True, "pages_audited": 1},
                }

            pre_hashes = []
            orig_fixfit = nd.fixfit_slides

            def spy_fixfit(pptx_p, pages, pass_idx=1):
                pre_hashes.append(hashlib.sha256(pptx_p.read_bytes()).hexdigest())
                return orig_fixfit(pptx_p, pages, pass_idx=pass_idx)

            with (
                patch.object(engine, "_try_render_previews", side_effect=fake_render),
                patch.object(engine, "audit_deck", side_effect=fake_audit),
                patch.object(nd, "fixfit_slides", side_effect=spy_fixfit),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                rc_rev = engine.main([
                    "build", "--spec", str(sp), "--index", str(work / "material-index.json"),
                    "--case", str(inp / "case.json"), "--input", str(inp),
                    "--work", str(work), "--output", str(out2),
                ])
            self.assertEqual(rc_rev, 0)
            self.assertTrue(pre_hashes, "fixfit should have been attempted")
            final_hash = hashlib.sha256((out2 / "academic-presentation.pptx").read_bytes()).hexdigest()
            self.assertEqual(final_hash, pre_hashes[0], "fixfit MUST revert PPTX byte-for-byte when overflow does not drop")
            pa = json.loads((out2 / "page-audit.json").read_text(encoding="utf-8"))
            self.assertTrue(any(r.get("reverted") is True for r in pa.get("fixfit_repairs", [])), pa)

    def test_proportional_col_widths_exact_sum_and_floor(self) -> None:
        widths = nd.compute_proportional_col_widths([2, 60, 4, 3, 25], 1000000, min_frac=0.08)
        self.assertEqual(sum(widths), 1000000)
        self.assertGreaterEqual(min(widths), 80000)
        self.assertGreater(widths[1], widths[4])
        self.assertGreater(widths[4], widths[0])


if __name__ == "__main__":
    unittest.main()
