#!/usr/bin/env python3
"""v6.0.0 regression & adversarial tests for figure-series-style-unifier (G01):
- SVG paint opacity multiplication (rgba/hsla/#rgba/#rrggbbaa, stop-opacity, inherited opacity, RGB% rounding, 148 CSS colors, marker arrows)
- In-place SVG & raster asset replacement preserving z-order, transforms, nested labels, connectors & #id/url(#...) integrity
- Nested manifests, CJK slugs, same-basename full-path disambiguation, shared-alias ambiguity, required_counts missing-panel audit
- Pure-raster series disambiguation, pre-init anchor requests, atomic corrupt-raster protection, border clipping & pixel invariance
"""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import contextlib
import io
import json
import pathlib
import tempfile
import unittest
import xml.etree.ElementTree as ET

try:
    from PIL import Image, ImageDraw
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

SKILL_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "scripts"))
import series_style_engine as sse


ICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
    '<defs><linearGradient id="grad1"><stop offset="0%" stop-color="#0072B2"/></linearGradient></defs>'
    '<circle id="body" cx="12" cy="12" r="8" fill="url(#grad1)"/>'
    '</svg>'
)


class TestSeriesV6Upgrades(unittest.TestCase):
    def test_svg_paint_opacity_multiplication_stop_opacity_named_colors_and_markers(self) -> None:
        raw = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="180" viewBox="0 0 320 180">'
            '<defs>'
            '<linearGradient id="g1">'
            '<stop offset="0%" stop-color="rgba(0, 114, 178, 0.5)" stop-opacity="0.4"/>'
            '</linearGradient>'
            '<marker id="arr" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto">'
            '<path d="M0,0 L8,4 L0,8 z" fill="salmon"/>'
            '</marker>'
            '</defs>'
            '<rect id="r1" x="10" y="10" width="80" height="40" style="fill:rgba(255,0,0,0.5);fill-opacity:0.5" stroke="#00ff0080" stroke-opacity="0.5"/>'
            '<rect id="r_inh" x="100" y="10" width="40" height="40" fill="rgba(255,0,0,0.5)" fill-opacity="inherit"/>'
            '<rect id="r_named" x="150" y="10" width="40" height="40" fill="rebeccapurple" stroke="turquoise"/>'
            '<path id="conn" d="M 10 90 L 200 90" stroke="rgb(50%, 50%, 50%)" stroke-width="2" marker-end="url(#arr)"/>'
            '</svg>'
        )
        # Exact CSS percentage rounding
        self.assertEqual(sse._norm_color("rgb(50%, 50%, 50%)"), "#808080")
        self.assertEqual(sse._norm_color("rebeccapurple"), "#663399")
        self.assertEqual(sse._norm_color("turquoise"), "#40e0d0")

        style = {
            "font_family": "DejaVu Sans",
            "palette": {"primary": "#0072b2", "accent": "#d55e00"},
            "connector_color": "#334155",
            "background": "#ffffff",
        }
        out = sse.harmonize(raw, style, {}, {})
        root = ET.fromstring(out)
        ns = "{http://www.w3.org/2000/svg}"

        stop = root.find(f".//{ns}stop")
        self.assertIsNotNone(stop)
        self.assertAlmostEqual(float(stop.get("stop-opacity", "0")), 0.2, places=6)
        self.assertEqual(stop.get("stop-color"), "#0072b2")

        r1 = root.find(f".//{ns}rect[@id='r1']")
        self.assertIsNotNone(r1)
        # Inline fill-opacity multiplied 0.5*0.5=0.25 AND mirrored to presentation attribute
        self.assertIn("fill-opacity:0.25", r1.get("style", ""))
        self.assertAlmostEqual(float(r1.get("fill-opacity", "0")), 0.25, places=6)
        self.assertAlmostEqual(float(r1.get("stroke-opacity", "0")), (128 / 255.0) * 0.5, places=4)

        r_inh = root.find(f".//{ns}rect[@id='r_inh']")
        self.assertIsNotNone(r_inh)
        # Inherited opacity cannot be multiplied numerically -> embedded alpha preserved safely
        self.assertEqual(r_inh.get("fill"), "rgba(255,0,0,0.5)")

        marker_path = root.find(f".//{ns}marker/{ns}path")
        self.assertIsNotNone(marker_path)
        self.assertEqual(marker_path.get("fill"), "#334155")

        r_named = root.find(f".//{ns}rect[@id='r_named']")
        self.assertIsNotNone(r_named)
        self.assertIn(r_named.get("fill"), {"#0072b2", "#d55e00", "#334155", "#ffffff", "#000000"})

    def test_in_place_replacement_preserves_zorder_transforms_nested_labels_connectors_and_refs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "tube.svg").write_text(ICON_SVG, encoding="utf-8")
            host = (
                '<svg xmlns="http://www.w3.org/2000/svg" width="500" height="220" viewBox="0 0 500 220">'
                '<defs>'
                '<linearGradient id="grad1"><stop offset="0%" stop-color="#111111"/></linearGradient>'
                '<clipPath id="cp1"><rect x="0" y="0" width="500" height="220"/></clipPath>'
                '<mask id="m1"><rect x="0" y="0" width="500" height="220" fill="#ffffff"/></mask>'
                '<marker id="arr" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto">'
                '<path d="M0,0 L8,4 L0,8 z" fill="#334155"/></marker>'
                '</defs>'
                '<rect id="bg" x="0" y="0" width="500" height="220" fill="url(#grad1)"/>'
                '<g id="stage_1" transform="translate(20 30)" clip-path="url(#cp1)" opacity="0.9" mask="url(#m1)">'
                '<title>Stage 1</title>'
                '<rect id="old_icon" x="10" y="10" width="60" height="60" fill="#ff0000"/>'
                '<g id="lbl_grp" class="label"><text x="40" y="95">样品管</text></g>'
                '<path id="conn_1" d="M 80 40 L 180 40" stroke="#334155" marker-end="url(#arr)"/>'
                '</g>'
                '<rect id="slot_raster" x="260" y="30" width="80" height="80" transform="rotate(5 300 70)" opacity="0.85" fill="#cccccc"/>'
                '<text id="after_text" x="260" y="140">Final</text>'
                '</svg>'
            )
            # 1) Replace group slot in-place with SVG symbol (colliding grad1 ID!)
            out_svg, fact = sse.replace_asset(
                host, "stage_1", "tube.svg", root, allow_group_replace=True, embed_mode="symbol"
            )
            doc = sse.validate_svg_integrity(out_svg, check_refs=True)
            ns = "{http://www.w3.org/2000/svg}"
            stage = doc.find(f".//{ns}g[@id='stage_1']")
            self.assertIsNotNone(stage)
            self.assertEqual(stage.get("transform"), "translate(20 30)")
            self.assertEqual(stage.get("clip-path"), "url(#cp1)")
            self.assertEqual(stage.get("opacity"), "0.9")
            self.assertEqual(stage.get("mask"), "url(#m1)")
            tags = [ch.tag.split("}")[-1] for ch in list(stage)]
            # Exact z-order: title -> use (in old_icon's slot) -> label <g> -> connector <path>
            self.assertEqual(tags, ["title", "use", "g", "path"])
            self.assertEqual("".join(stage.find(f".//{ns}text").itertext()), "样品管")
            self.assertIsNotNone(stage.find(f".//{ns}path[@id='conn_1']"))
            self.assertEqual(fact["child_index"], 1)

            # 2) Replace rect slot in-place with validated raster PNG preserving index & attrs
            if HAS_PIL:
                png_p = root / "icon.png"
                Image.new("RGBA", (32, 32), (0, 114, 178, 255)).save(png_p)
                out_svg2, rfact = sse.replace_asset(out_svg, "slot_raster", "icon.png", root)
                doc2 = sse.validate_svg_integrity(out_svg2, check_refs=True)
                top_ids = [ch.get("id") for ch in list(doc2)]
                self.assertEqual(top_ids.index("slot_raster") + 1, top_ids.index("after_text"))
                wrapped = doc2.find(f".//{ns}g[@id='slot_raster']")
                self.assertEqual(wrapped.get("transform"), "rotate(5 300 70)")
                self.assertEqual(wrapped.get("opacity"), "0.85")
                self.assertEqual(rfact["asset_kind"], "raster")
                img_el = wrapped.find(f"{ns}image")
                self.assertTrue(img_el.get("href", "").startswith("data:image/png;base64,"))

    def test_nested_manifest_same_basename_cjk_label_and_required_counts(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            inp, work, out = root / "in", root / "work", root / "out"
            assets_dir = inp / "assets"
            assets_dir.mkdir(parents=True)
            (assets_dir / "series_a.svg").write_text(ICON_SVG, encoding="utf-8")
            (assets_dir / "other.svg").write_text(ICON_SVG, encoding="utf-8")
            panel = (
                '<svg xmlns="http://www.w3.org/2000/svg" width="480" height="200" viewBox="0 0 480 200">'
                '<g><rect x="20" y="20" width="50" height="50" fill="#0072B2"/>'
                '<g class="label"><text x="45" y="90">取样</text></g>'
                '<path id="edge_1" d="M 80 45 L 150 45" stroke="#334155" marker-end="url(#arr)"/>'
                '</g></svg>'
            )
            (inp / "series_a.svg").write_text(panel, encoding="utf-8")
            (inp / "case.json").write_text('{"case_id":"G01_V6_NESTED"}', encoding="utf-8")
            cfg = {
                "assets_map": {
                    "assets": [{"asset_id": "tube", "source": {"path": "series_a.svg"}, "aliases": "试管"}],
                    "stage_to_asset": [{"stage_id": "collect", "asset_id": "tube", "display_label": "取样"}],
                    "required_counts": {"tube": {"series_a": 1}},
                }
            }
            (assets_dir / "assets_map.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")

            # Traversal & duplicate basename must return None
            self.assertIsNone(sse._resolve_input_asset_path("../series_a.svg", inp))
            self.assertIsNone(sse._resolve_input_asset_path("missing/series_a.svg", inp))

            args = ["--case", str(inp / "case.json"), "--input", str(inp), "--work", str(work), "--output", str(out)]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(sse.main(["init", *args]), 0)
                starter = work / "series-spec.starter.json"
                plan = json.loads(starter.read_text(encoding="utf-8"))
                self.assertEqual(plan["target_svgs"], ["series_a.svg"])
                self.assertEqual(plan["assets_map_path"], "assets/assets_map.json")
                self.assertEqual(sse.main(["build", *args, "--spec", str(starter), "--strict"]), 0)

            exported = json.loads((out / "asset_mapping.json").read_text(encoding="utf-8"))
            self.assertTrue(exported["asset_count_audit"]["passed"])
            self.assertEqual(exported["asset_count_audit"]["counts_by_figure"]["series_a"], {"tube": 1})
            out_svg = (out / "series_a.svg").read_text(encoding="utf-8")
            self.assertIn("取样", out_svg)
            self.assertIn('id="edge_1"', out_svg)

            # Shared alias ambiguity guard + missing-figure required_counts detection
            ambig = {
                "assets": {
                    "a": {"file": "assets/series_a.svg", "labels": ["取样"]},
                    "b": {"asset_path": "assets/other.svg", "labels": ["取样"]},
                }
            }
            m_amb = sse._parse_assets_manifest(ambig, inp)
            raw_unchanged, facts_none = sse.auto_bind_assets(panel, m_amb, inp, {}, {})
            self.assertEqual((raw_unchanged, facts_none), (panel, []))

            audit_miss = sse._audit_required_counts(
                ["series_a.svg"], out, {"tube": {"series_a": 1, "series_b": 2}}, {},
                {"series_a.svg": [{"asset_id": "tube", "symbol_id": "sym_tube"}]},
            )
            self.assertFalse(audit_miss["passed"])
            self.assertEqual(audit_miss["mismatches"][0]["figure"], "series_b")

    @unittest.skipUnless(HAS_PIL, "Pillow required")
    def test_raster_series_init_corrupt_guard_clipping_and_advisory_invariance(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            inp, work, out = root / "in", root / "work", root / "out"
            (inp / "assets").mkdir(parents=True)
            work.mkdir(); out.mkdir()

            # Series rasters + asset raster
            p_a = inp / "series_a.png"
            im_a = Image.new("RGB", (320, 200), (255, 255, 255))
            ImageDraw.Draw(im_a).rectangle([50, 50, 150, 140], fill=(0, 114, 178))
            im_a.save(p_a)

            p_b = inp / "series_b.png"
            im_b = Image.new("RGB", (320, 200), (255, 255, 255))
            ImageDraw.Draw(im_b).rectangle([0, 0, 319, 30], fill=(255, 0, 255))  # clipped + off-palette
            im_b.save(p_b)

            Image.new("RGB", (48, 48), (0, 114, 178)).save(inp / "assets" / "tube.png")
            (inp / "assets_map.json").write_text(json.dumps({"tube": "assets/tube.png"}), encoding="utf-8")
            (inp / "style.json").write_text(json.dumps({"font_family": "DejaVu Sans", "palette": {"primary": "#0072B2"}, "background": "#FFFFFF"}), encoding="utf-8")
            (inp / "case.json").write_text(json.dumps({"case_id": "G01_V6_RASTER"}), encoding="utf-8")

            args = ["--case", str(inp / "case.json"), "--input", str(inp), "--work", str(work), "--output", str(out)]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(sse.main(["init", *args]), 0)

            mat = json.loads((work / "material-index.json").read_text(encoding="utf-8"))
            self.assertEqual(mat["series_rasters_detected"], ["series_a.png", "series_b.png"])
            self.assertEqual(mat["asset_rasters_detected"], ["assets/tube.png"])
            # Pure-raster series pre-emits anchor-locked image_model_requests.json at init
            req_doc = json.loads((work / "image_model_requests.json").read_text(encoding="utf-8"))
            self.assertEqual(req_doc["mode"], "raster_series_anchor_lock")
            self.assertEqual(req_doc["pending_count"], 2)
            self.assertEqual(req_doc["requests"][0]["target_dimensions"], [320, 200])

            # Corrupt raster must NOT overwrite existing valid target
            valid_dst = out / "series_a.png"
            sse._atomic_copy_validated_raster(p_a, valid_dst)
            orig_bytes = valid_dst.read_bytes()
            bad_png = work / "corrupt.png"
            bad_png.write_bytes(b"NOT_A_PNG")
            with self.assertRaises(ValueError):
                sse._atomic_copy_validated_raster(bad_png, valid_dst)
            self.assertEqual(valid_dst.read_bytes(), orig_bytes)

            # Border clipping & off-palette dominant detection
            rc = sse._raster_series_consistency([p_a, p_b], locked_palette={"#0072b2", "#ffffff", "#000000"})
            self.assertIn("series_b.png", rc["border_clipping_panels"])
            self.assertNotIn("series_a.png", rc["border_clipping_panels"])
            self.assertTrue(len(rc["palette_alignment_by_panel"]["series_b.png"]["off_palette_dominant"]) >= 1)

            # Advisory untouched-region pixel invariance
            mod_a = work / "series_a_edited.png"
            im_mod = im_a.copy()
            ImageDraw.Draw(im_mod).rectangle([60, 60, 120, 110], fill=(213, 94, 0))
            im_mod.save(mod_a)
            inv_ok = sse.check_raster_pixel_invariance(p_a, mod_a, edit_boxes=[[50, 50, 150, 140]])
            self.assertTrue(inv_ok["invariant"])
            self.assertEqual(inv_ok["outside_changed_pixels"], 0)


if __name__ == "__main__":
    unittest.main()
