"""Verify CLI usability: command aliases, workspace auto-detection, interactive picker and error hints."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from odoo_dev import cli


class CliUsabilityTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        env = patch.dict(
            os.environ,
            {
                "HOME": str(self.root),
                "NO_COLOR": "1",
                "COLUMNS": "88",
                "ODOO_DEV_SOURCES": str(self.root / "sources.json"),
            },
        )
        env.start()
        self.addCleanup(env.stop)

    def invoke(self, *args, status=0, cwd=None):
        prev = Path.cwd()
        if cwd is not None:
            os.chdir(cwd)
        out, err = io.StringIO(), io.StringIO()
        try:
            with redirect_stdout(out), redirect_stderr(err), patch("sys.stdin", io.StringIO("")):
                try:
                    cli.main(list(map(str, args)))
                except SystemExit as exc:
                    self.assertEqual(exc.code, status, (err.getvalue() + out.getvalue())[:400])
                else:
                    self.assertEqual(status, 0, out.getvalue()[:400])
        finally:
            os.chdir(prev)
        return out.getvalue(), err.getvalue()

    def test_new_alias_auto_detects_workspace_series_and_addons_custom(self):
        ws = self.root / "tienda_norte"
        (ws / "addons/custom").mkdir(parents=True)
        (ws / ".odoo-dev.json").write_text(
            json.dumps({"name": "tienda_norte", "series": "19.0", "database": "tienda_norte", "port": 8069, "mode": "docker"}),
            encoding="utf-8",
        )
        out, err = self.invoke("new", "mi_ventas", "--text", cwd=ws)
        self.assertFalse(err)
        self.assertIn("MÓDULO CREADO", out)
        self.assertIn("19.0", out)
        self.assertIn("odoo-dev review", out)
        self.assertTrue((ws / "addons/custom/mi_ventas/__manifest__.py").is_file())

    def test_review_style_and_validate_show_distinct_titles_and_file_counts(self):
        addon = self.root / "demo_mod"
        self.invoke("new", str(addon), "-v", "19", "--json")
        rev, _ = self.invoke("review", str(addon), "-v", "19", "--text")
        sty, _ = self.invoke("style", str(addon), "-v", "19", "--text")
        val, _ = self.invoke("validate-addon", str(addon), "-v", "19", "--text")
        self.assertIn("Revisión estática", rev)
        self.assertIn("Estilo OCA", sty)
        self.assertIn("Validación de módulo", val)
        self.assertIn("archivos", sty)

    def test_help_and_usage_errors_are_actionable(self):
        help_out, _ = self.invoke("help", "new")
        self.assertIn("--format FORMATO", help_out)
        self.assertIn("odoo-dev new", help_out)

        _, err_ver = self.invoke("new", "demo", status=2, cwd=self.root)
        self.assertIn("-v 19", err_ver)
        self.assertIn("odoo-dev init", err_ver)

        _, err_fmt = self.invoke("plan", "--format", "xml", "hola", status=2, cwd=self.root)
        self.assertIn("human, json, compact, toon", err_fmt)
        self.assertNotIn("xml", err_fmt)

    def test_workspace_overview_no_input_uses_clean_spanish(self):
        out, err = self.invoke("workspace", "--no-input", "--text", cwd=self.root)
        self.assertFalse(err)
        self.assertIn("Espacio de trabajo", out)
        self.assertIn("17.0, 18.0, 19.0", out)
        self.assertNotIn("('17.0'", out)

    def test_missing_version_recommends_configured_projects(self):
        home_ws = self.root / "OdooProjects/crm_prod"
        home_ws.mkdir(parents=True)
        (home_ws / ".odoo-dev.json").write_text(
            json.dumps({"name": "crm_prod", "series": "18.0", "database": "crm_prod", "port": 8070, "mode": "docker"}),
            encoding="utf-8",
        )
        _, err = self.invoke("review", status=2, cwd=self.root)
        self.assertIn("crm_prod (18.0)", err)
        self.assertIn("odoo-dev workspace list", err)
        # Machine JSON must never leak local workspace names/paths
        out_json, err_json = self.invoke("review", "--json", status=2, cwd=self.root)
        self.assertFalse(err_json)
        self.assertNotIn("crm_prod", out_json)

    def test_interactive_picker_selects_configured_project_for_new(self):
        home_ws = self.root / "OdooProjects/tienda_19"
        (home_ws / "addons/custom").mkdir(parents=True)
        (home_ws / ".odoo-dev.json").write_text(
            json.dumps({"name": "tienda_19", "series": "19.0", "database": "tienda_19", "port": 8071, "mode": "docker"}),
            encoding="utf-8",
        )
        out, err = io.StringIO(), io.StringIO()
        prev = Path.cwd()
        os.chdir(self.root)
        try:
            with redirect_stdout(out), redirect_stderr(err), \
                    patch("sys.stdin.isatty", return_value=True), \
                    patch("sys.stdout.isatty", return_value=True), \
                    patch("odoo_dev.cli.project_picker.select_option", return_value="1"):
                cli.main(["new", "mi_pos"])
        finally:
            os.chdir(prev)
        self.assertFalse(err.getvalue())
        self.assertIn("MÓDULO CREADO", out.getvalue())
        self.assertTrue((home_ws / "addons/custom/mi_pos/__manifest__.py").is_file())
