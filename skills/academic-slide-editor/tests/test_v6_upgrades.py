#!/usr/bin/env python3
"""v6.0.0 regression & adversarial tests for academic-slide-editor:
1. body_idx-free flexible title & bullet targeting (same/trim/expand) preserving run style & untouched-slide XML hash.
2. Native chart point dual-sync (XML <c:numCache> + embedded .xlsx) on bar/column (with negative invertIfNegative=0)
   and XY scatter charts, plus update_chart_title, nudge_chart_label, and cross-object stale-number advisories.
3. Sequential multi-edit readback consistency on the same textbox and table cell.
4. Safe non-blocking post-edit PDF overflow/collision refit with strict auto-revert & no-LibreOffice fallback.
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
import xml.etree.ElementTree as ET
import zipfile
from unittest.mock import patch

SKILL_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "scripts"))

import native_deck as nd
import ppt_engine as engine

try:
    from pptx import Presentation
    from pptx.chart.data import CategoryChartData, XyChartData
    from pptx.dml.color import RGBColor
    from pptx.enum.chart import XL_CHART_TYPE
    from pptx.util import Inches, Pt
    HAS_PPTX = True
except ImportError:
    HAS_PPTX = False


@unittest.skipUnless(HAS_PPTX, "python-pptx required")
class TestV6AcademicSlideEditorUpgrades(unittest.TestCase):
    def _run_init_build(self, inp: pathlib.Path, work: pathlib.Path, out: pathlib.Path, spec: dict, no_preview: bool = True):
        args = ["--case", str(inp / "case.json"), "--input", str(inp), "--work", str(work), "--output", str(out)]
        with contextlib.redirect_stdout(io.StringIO()):
            rc_init = engine.main(["init", *args])
        self.assertEqual(rc_init, 0)
        sp = work / "deck-spec.json"
        sp.write_text(json.dumps(spec), encoding="utf-8")
        cmd = ["build", *args, "--spec", str(sp), "--index", str(work / "material-index.json")]
        if no_preview:
            cmd.append("--no-preview")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc_build = engine.main(cmd)
        return rc_build, buf.getvalue()

    def test_flexible_body_idx_free_targeting_and_sequential_multi_edit_readback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            inp, work, out = root / "in", root / "work", root / "out"
            inp.mkdir()

            prs = Presentation()
            # Slide 1: Free title box (blank layout) + styled body textbox + table
            s1 = prs.slides.add_slide(prs.slide_layouts[6])
            tbox = s1.shapes.add_textbox(Inches(0.6), Inches(0.4), Inches(8.8), Inches(0.8))
            tbox.text_frame.text = "Draft Findings Overview"
            tbox.text_frame.paragraphs[0].runs[0].font.size = Pt(24)
            bbox = s1.shapes.add_textbox(Inches(0.6), Inches(1.5), Inches(5.0), Inches(3.2))
            p0 = bbox.text_frame.paragraphs[0]
            r0 = p0.add_run()
            r0.text = "Baseline efficiency: 71.0%."
            r0.font.size = Pt(16)
            r0.font.color.rgb = RGBColor(0x1E, 0x3A, 0x5F)
            tbl = s1.shapes.add_table(2, 2, Inches(6.0), Inches(1.5), Inches(3.4), Inches(1.4)).table
            tbl.cell(0, 0).text = "Metric"
            tbl.cell(0, 1).text = "Value"
            tbl.cell(1, 0).text = "Yield"
            tbl.cell(1, 1).text = "80% (draft)"
            tbl_id = s1.shapes[-1].shape_id

            # Slide 2: Untouched slide (must remain byte-exact)
            s2 = prs.slides.add_slide(prs.slide_layouts[1])
            s2.shapes.title.text = "Untouched Methodology"
            s2.placeholders[1].text = "Keep every XML byte identical."
            untouched_hash_before = nd.snapshot(s2)

            prs.save(str(inp / "starting.pptx"))
            (inp / "case.json").write_text(
                json.dumps({"case_id": "V6-SEQ", "output_contract": {"required_files": ["result.json"]}}),
                encoding="utf-8",
            )

            # Edit slide 1 WITHOUT body_idx, expanding 1 bullet -> 3 bullets, AND sequential multi-edits on table cell!
            spec = {
                "case_id": "V6-SEQ",
                "mode": "edit_existing",
                "starting_deck_rel": "starting.pptx",
                "slides": [
                    {
                        "slide_number": 1,
                        "edit_reason": "Update free title, expand bullets without body_idx, and apply sequential cell edits",
                        "title": "Verified Findings Overview",
                        "bullets": [
                            "Baseline efficiency: 71.0%.",
                            "Revised tandem efficiency: 88.4%.",
                            "Tested over 50 h continuous operation.",
                        ],
                        "patches": [
                            {"shape_id": tbl_id, "operation": "replace_cell", "cell": [1, 1], "old": "80%", "new": "85%"},
                            {"shape_id": tbl_id, "operation": "replace_cell", "cell": [1, 1], "old": "(draft)", "new": "(verified)"},
                            {"shape_id": bbox.shape_id, "operation": "replace_text", "old": "88.4%", "new": "89.2%"},
                        ],
                    }
                ],
            }
            rc, out_txt = self._run_init_build(inp, work, out, spec, no_preview=True)
            self.assertEqual(rc, 0, out_txt)

            ledger = json.loads((out / "slide-diff-ledger.json").read_text(encoding="utf-8"))
            self.assertTrue(ledger[0]["reopened_verified"], ledger)
            self.assertTrue(all(op["reopened_match"] for op in ledger[0]["operations"]), ledger[0]["operations"])

            final_prs = Presentation(str(out / json.loads((out / "result.json").read_text(encoding="utf-8"))["primary_pptx"]))
            self.assertEqual(nd.snapshot(final_prs.slides[1]), untouched_hash_before)
            reopened_body = nd.shape_by_id(final_prs.slides[0], bbox.shape_id)
            self.assertIn("89.2%", reopened_body.text)
            self.assertEqual(len(reopened_body.text_frame.paragraphs), 3)
            # Expanded paragraph inherits original 16pt run styling!
            self.assertEqual(reopened_body.text_frame.paragraphs[2].runs[0].font.size, Pt(16))
            reopened_tbl = nd.shape_by_id(final_prs.slides[0], tbl_id).table
            self.assertEqual(reopened_tbl.cell(1, 1).text, "85% (verified)")

    def test_chart_point_dual_sync_negative_bar_scatter_title_and_stale_warning(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            inp, work, out = root / "in", root / "work", root / "out"
            inp.mkdir()

            prs = Presentation()
            # Slide 1: Column chart + sibling textbox holding old number (triggers cross-object advisory)
            s1 = prs.slides.add_slide(prs.slide_layouts[5])
            s1.shapes.title.text = "Overpotential Shift"
            cd = CategoryChartData()
            cd.categories = ["Bare", "Tandem"]
            cd.add_series("Shift_mV", (12.0, 25.0))
            bar_sh = s1.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(1.6), Inches(6.0), Inches(4.5), cd)
            bar_sh.chart.has_title = True
            bar_sh.chart.chart_title.text_frame.text = "Draft Shift"
            sib = s1.shapes.add_textbox(Inches(7.0), Inches(2.0), Inches(2.5), Inches(1.5))
            sib.text_frame.text = "Old Tandem shift: 25.0 mV"

            # Slide 2: XY Scatter chart
            s2 = prs.slides.add_slide(prs.slide_layouts[5])
            s2.shapes.title.text = "Arrhenius Fit"
            xy = XyChartData()
            ser = xy.add_series("Cat-A")
            ser.add_data_point(300, 1.2)
            ser.add_data_point(400, 4.8)
            xy_sh = s2.shapes.add_chart(XL_CHART_TYPE.XY_SCATTER_LINES, Inches(1.0), Inches(1.6), Inches(7.0), Inches(4.5), xy)

            # Slide 3: Untouched
            s3 = prs.slides.add_slide(prs.slide_layouts[1])
            s3.shapes.title.text = "Untouched"
            s3_hash = nd.snapshot(s3)

            prs.save(str(inp / "starting.pptx"))
            (inp / "case.json").write_text(
                json.dumps({"case_id": "V6-CHART", "output_contract": {"required_files": ["result.json"]}}),
                encoding="utf-8",
            )

            spec = {
                "case_id": "V6-CHART",
                "mode": "edit_existing",
                "starting_deck_rel": "starting.pptx",
                "slides": [
                    {
                        "slide_number": 1,
                        "edit_reason": "Update Tandem shift to negative value, update chart title, nudge label",
                        "patches": [
                            {
                                "shape_id": bar_sh.shape_id,
                                "operation": "update_chart_point",
                                "series": "Shift_mV",
                                "category": "Tandem",
                                "old": 25.0,
                                "new": -14.5,
                            },
                            {
                                "shape_id": bar_sh.shape_id,
                                "operation": "update_chart_title",
                                "target": "chart_title",
                                "old": "Draft Shift",
                                "new": "Verified Shift",
                            },
                            {
                                "shape_id": bar_sh.shape_id,
                                "operation": "nudge_chart_label",
                                "series": "Shift_mV",
                                "category": "Tandem",
                                "position": "above",
                                "dy": -0.04,
                            },
                        ],
                    },
                    {
                        "slide_number": 2,
                        "edit_reason": "Update 400 K scatter y-value",
                        "patches": [
                            {
                                "shape_id": xy_sh.shape_id,
                                "operation": "update_chart_point",
                                "series": "Cat-A",
                                "category": "400",
                                "old": 4.8,
                                "new": 5.35,
                            }
                        ],
                    },
                ],
            }
            rc, out_txt = self._run_init_build(inp, work, out, spec, no_preview=True)
            self.assertEqual(rc, 0, out_txt)

            res = json.loads((out / "result.json").read_text(encoding="utf-8"))
            self.assertEqual(res["status"], "completed")
            self.assertEqual(res["untouched_pages"], [3])
            val = json.loads((out / "validation.json").read_text(encoding="utf-8"))
            self.assertTrue(any("cross_object_sync_check" in w for w in val["warnings"]), val["warnings"])

            ledger = json.loads((out / "slide-diff-ledger.json").read_text(encoding="utf-8"))
            self.assertTrue(all(r["reopened_verified"] for r in ledger), ledger)

            final_prs = Presentation(str(out / res["primary_pptx"]))
            self.assertEqual(nd.snapshot(final_prs.slides[2]), s3_hash)
            # Check invertIfNegative=0 on updated negative bar chart AND embedded xlsx value!
            c_ns = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
            ch_el = nd.shape_by_id(final_prs.slides[0], bar_sh.shape_id).chart.part._element
            inv = ch_el.find(f".//{c_ns}ser/{c_ns}invertIfNegative")
            self.assertIsNotNone(inv)
            self.assertEqual(inv.get("val"), "0")
            wb_part = next(
                r.target_part for r in nd.shape_by_id(final_prs.slides[0], bar_sh.shape_id).chart.part.rels.values()
                if not r.is_external and r.reltype.endswith("/package")
            )
            with zipfile.ZipFile(io.BytesIO(wb_part.blob), "r") as zf:
                sheet_xml = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
                self.assertIn("-14.5", sheet_xml)

    def test_post_edit_refit_auto_revert_and_no_libreoffice_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            inp, work, out = root / "in", root / "work", root / "out"
            inp.mkdir()

            prs = Presentation()
            s1 = prs.slides.add_slide(prs.slide_layouts[1])
            s1.shapes.title.text = "Initial Title"
            s1.placeholders[1].text = "Initial finding line."
            s1.placeholders[1].text_frame.paragraphs[0].runs[0].font.size = Pt(22)
            s2 = prs.slides.add_slide(prs.slide_layouts[1])
            s2.shapes.title.text = "Untouched Slide"
            s2_hash = nd.snapshot(s2)
            prs.save(str(inp / "starting.pptx"))
            (inp / "case.json").write_text(
                json.dumps({"case_id": "V6-REFIT", "output_contract": {"required_files": ["result.json"]}}),
                encoding="utf-8",
            )
            spec = {
                "case_id": "V6-REFIT",
                "mode": "edit_existing",
                "starting_deck_rel": "starting.pptx",
                "slides": [
                    {
                        "slide_number": 1,
                        "edit_reason": "Update finding line",
                        "bullets": ["Expanded detailed finding line that could overflow narrow slot."],
                    }
                ],
            }

            # 1. No-LibreOffice & No-PyMuPDF minimal fallback completes cleanly
            with (
                patch.object(engine, "_find_soffice", return_value=None),
                patch.object(engine, "try_import_pymupdf", return_value=None),
            ):
                rc, out_txt = self._run_init_build(inp, work, out, spec, no_preview=False)
            self.assertEqual(rc, 0, out_txt)
            self.assertEqual(json.loads((out / "result.json").read_text(encoding="utf-8"))["status"], "completed")

            # 2. Post-edit refit auto-reverts when trial geometry worsens / does not improve
            out2 = root / "out2"
            fake_pdf = out2 / "academic-presentation.pdf"

            def fake_render(pptx_p, odir, skip=False, pdf_only=False):
                fake_pdf.parent.mkdir(parents=True, exist_ok=True)
                fake_pdf.write_bytes(b"%PDF-1.4\n%%EOF\n")
                return {"pdf_rendered": True, "pdf_file": fake_pdf.name, "png_previews": [], "status": "pdf_rendered"}

            audit_calls = {"n": 0}
            orig_audit = engine.audit_deck

            def fake_audit(pptx_p, sp_obj, idir, prev):
                audit_calls["n"] += 1
                res_a = orig_audit(pptx_p, sp_obj, idir, {"pdf_rendered": False, "pdf_file": None, "png_previews": []})
                # Pass 1: 1 clipped span; Pass 2 (after refit): 2 clipped spans (worsened!) -> MUST revert!
                res_a["pages"][0]["pdf_geometry"] = {
                    "available": True,
                    "clipped_body_text_count": 1 if audit_calls["n"] == 1 else 2,
                    "text_overlaps": [],
                    "text_image_overlaps": [],
                }
                return res_a

            pre_hashes = []
            orig_refit = nd.safe_post_edit_refit_edited_shapes

            def spy_refit(pptx_p, mapping, scale=0.88):
                pre_hashes.append(hashlib.sha256(pptx_p.read_bytes()).hexdigest())
                return orig_refit(pptx_p, mapping, scale=scale)

            with (
                patch.object(engine, "_try_render_previews", side_effect=fake_render),
                patch.object(engine, "audit_deck", side_effect=fake_audit),
                patch.object(nd, "safe_post_edit_refit_edited_shapes", side_effect=spy_refit),
            ):
                rc2, out_txt2 = self._run_init_build(inp, work, out2, spec, no_preview=False)
            self.assertEqual(rc2, 0, out_txt2)
            self.assertTrue(pre_hashes)
            final_hash = hashlib.sha256((out2 / "academic-presentation.pptx").read_bytes()).hexdigest()
            self.assertEqual(final_hash, pre_hashes[0], "Post-edit refit MUST revert byte-for-byte if geometry worsens")
            pa = json.loads((out2 / "page-audit.json").read_text(encoding="utf-8"))
            self.assertTrue(pa["post_edit_refit"]["reverted"])
            self.assertEqual(pa["post_edit_refit"]["state"], "reverted")
            self.assertEqual(nd.snapshot(Presentation(str(out2 / "academic-presentation.pptx")).slides[1]), s2_hash)


if __name__ == "__main__":
    unittest.main()
