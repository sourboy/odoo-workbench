import importlib.util
import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from odoo_dev import api as server
from odoo_dev.guidance import version_profile
from odoo_dev.ux import experience_plan, ux_summary

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/views/odoo_website_design"
spec = importlib.util.spec_from_file_location("website_audit", SKILL / "scripts/audit_website.py")
audit = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = audit
spec.loader.exec_module(audit)

BAD_PALETTE = """
$o-color-palettes: map-merge($o-color-palettes, (
    'bad': (
        'o-color-1': #BEDB39,
        'o-color-2': #2C3E50,
        'o-color-3': #ECF0F1,
        'o-color-4': #FFFFFF,
        'o-color-5': #9DB82F,
    ),
));
.btn:focus { outline: none; }
@keyframes pulse { from { opacity: 0; } to { opacity: 1; } }
"""

BAD_TEMPLATE = """<odoo>
<template id="page_a">
    <section class="o_cc o_cc1">
        <h1>Inicio</h1>
        <h3>Salto</h3>
        <img src="/x.png"/>
        <div style="color: #ff0000">texto</div>
        <a href="https://example.com" target="_blank">x</a>
        <button onclick="go()" tabindex="2">Ir</button>
        <script src="https://cdn.example.com/lib.js"></script>
        <div class="row g-5"><div class="col"><table class="table"><tr><td>1</td></tr></table></div></div>
    </section>
</template>
<template id="page_b">
    <h2>Otra plantilla empieza en h2</h2>
    <Img src="'/builder/opt.svg'"/>
</template>
</odoo>
"""

GOOD_TEMPLATE = """<odoo>
<template id="home">
    <section class="s_cover o_cc o_cc1 pt64 pb64">
        <h1>Propuesta</h1>
        <h2>Detalle</h2>
        <img src="/web/image/x" alt="Equipo revisando un pedido"/>
        <a class="btn btn-primary" href="/contactus">Solicitar demo</a>
        <a href="https://example.com" target="_blank" rel="noopener noreferrer">Fuente</a>
        <div class="row g-4 g-lg-5"><div class="col"><div class="table-responsive">
            <table class="table"><tr><td class="text-end text-nowrap">1.240,00 €</td></tr></table>
        </div></div></div>
    </section>
</template>
</odoo>
"""


def _write(root, files):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def _codes(result):
    return {(f["code"], f["severity"]) for f in result["findings"]}


class WebsiteAuditTests(unittest.TestCase):
    def test_flags_contrast_focus_markup_and_privacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, {"static/src/scss/theme.scss": BAD_PALETTE, "views/pages.xml": BAD_TEMPLATE})
            result = audit.audit([root])
        codes = _codes(result)
        self.assertFalse(result["ok"])
        for expected in [("palette-contrast", "ERROR"), ("focus-removed", "ERROR"), ("reduced-motion", "WARN"),
                         ("heading-skip", "WARN"), ("img-alt", "WARN"), ("inline-color", "WARN"),
                         ("blank-rel", "INFO"), ("inline-handler", "WARN"), ("tabindex", "WARN"),
                         ("external-resource", "WARN"), ("gutter-overflow", "WARN"), ("table-overflow", "WARN")]:
            self.assertIn(expected, codes)
        alts = [f for f in result["findings"] if f["code"] == "img-alt"]
        self.assertEqual(len(alts), 1, "Owl <Img> components are not HTML images")
        skips = [f for f in result["findings"] if f["code"] == "heading-skip"]
        self.assertEqual(len(skips), 1, "heading order restarts in each QWeb template")

    def test_clean_page_passes_and_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, {"views/home.xml": GOOD_TEMPLATE, "bad/theme.scss": BAD_PALETTE})
            self.assertEqual(audit.audit([root / "views"])["findings"], [])
            with redirect_stdout(io.StringIO()):
                self.assertEqual(audit.main([str(root / "views/home.xml")]), 0)
                self.assertEqual(audit.main([str(root / "bad")]), 1)
            out = io.StringIO()
            with redirect_stdout(out):
                audit.main([str(root / "missing"), "--json"])
            self.assertEqual(json.loads(out.getvalue())["findings"][0]["code"], "missing")

    def test_skips_vendored_tests_and_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            root = Path(tmp)
            _write(root, {"static/lib/vendor.css": BAD_PALETTE, "tests/fixture.xml": BAD_TEMPLATE})
            _write(Path(outside), {"leak.scss": BAD_PALETTE})
            (root / "linked.scss").symlink_to(Path(outside) / "leak.scss")
            result = audit.audit([root])
        self.assertEqual((result["scanned_files"], result["findings"]), (0, []))

    def test_documented_preset_meets_its_own_contrast_rules(self):
        doc = (SKILL / "references/tema-website.md").read_text(encoding="utf-8")
        blocks = re.findall(r"```scss\n(.*?)```", doc, re.S)
        preset = next(b for b in blocks if "$o-color-palettes" in b)
        website_css = next(b for b in blocks if "#wrapwrap" in b)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, {"primary_variables.scss": preset, "website.scss": website_css})
            result = audit.audit([root])
        self.assertEqual([f for f in result["findings"] if f["severity"] != "INFO"], [])
        self.assertIn("#0058AF", " ".join(f["message"] for f in result["findings"] if f["code"] == "link-shift"))
        palette = dict(audit.PALETTE_ENTRY.findall(preset))
        self.assertGreaterEqual(audit.contrast(audit.odoo_link_color(palette["o-color-1"], palette["o-color-4"]),
                                               palette["o-color-4"]), 4.5)
        self.assertGreaterEqual(audit.contrast(palette["o-color-1"], palette["o-color-5"]), 3.0)

    def test_link_color_matches_odoo_auto_contrast(self):
        # Values read from --o-cc1-link in an Odoo 19 render (custom preset and default Odoo palette).
        self.assertEqual(audit.odoo_link_color("#0067CE", "#FFFFFF"), "#0058AF")
        self.assertEqual(audit.odoo_link_color("#714B67", "#FFFFFF"), "#65435C")
        self.assertEqual(audit.odoo_link_color("#000000", "#FFFFFF"), "#000000")

    def test_each_palette_in_a_file_is_checked(self):
        two = BAD_PALETTE.replace("'bad'", "'first'") + "\n'o-color-1': #0067CE,\n'o-color-4': #FFFFFF,\n'o-color-3': #F1F1F1,\n'o-color-5': #1B1B1B,\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write(Path(tmp), {"p.scss": two})
            lines = {f["line"] for f in audit.audit([Path(tmp)])["findings"] if f["code"] == "palette-contrast"}
        self.assertEqual(lines, {4})

    def test_contrast_formula(self):
        self.assertEqual(audit.contrast("#000000", "#FFFFFF"), 21.0)
        self.assertEqual(audit.contrast("#fff", "#FFFFFF"), 1.0)


class WebsiteRoutingTests(unittest.TestCase):
    def test_website_tasks_reach_the_design_skill(self):
        for task in ["Diseñar la página de inicio del sitio web de la empresa",
                     "crear un tema para el website con paleta de colores",
                     "landing page con snippets", "auditar sitio web accesibilidad"]:
            with self.subTest(task=task):
                first = server.find_skill_for_task(task, "18", 3).splitlines()[1]
                self.assertIn("views/odoo_website_design", first)

    def test_existing_routes_keep_priority(self):
        self.assertIn("business/odoo_controllers",
                      server.find_skill_for_task("website route con csrf", "18", 3).splitlines()[1])
        self.assertIn("views/odoo_user_experience",
                      server.find_skill_for_task("experiencia de usuario de la vista formulario", "18", 3).splitlines()[1])

    def test_ux_plan_adds_website_guidance_only_for_sites(self):
        profile = version_profile("18")
        site = experience_plan("landing del sitio web para ventas", "read", profile)
        self.assertEqual(site["website"]["reference"], "views/odoo_website_design")
        self.assertIn("Sitio web · views/odoo_website_design", ux_summary(site))
        backend = experience_plan("pedidos de venta", "read", profile)
        self.assertNotIn("website", backend)
        self.assertNotIn("Sitio web", ux_summary(backend))


if __name__ == "__main__":
    unittest.main()
