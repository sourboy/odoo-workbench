"""External CLI contracts in an empty directory with no source registry."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class ConsoleTests(unittest.TestCase):
    def run_cli(self, *args, code=0, width=64):
        with tempfile.TemporaryDirectory() as folder:
            env = dict(os.environ, HOME=folder, COLUMNS=str(width), NO_COLOR="1",
                       ODOO_DEV_SOURCES=str(Path(folder) / "sources.json"))
            p = subprocess.run([sys.executable, "-m", "odoo_dev", *args], cwd=folder, env=env,
                               input="", capture_output=True, text=True, timeout=10)
        self.assertEqual(p.returncode, code, (p.stderr + p.stdout)[:300])
        self.assertNotIn("\x1b", p.stdout + p.stderr)
        return p

    def test_welcome_needs_no_input_or_project(self):
        out = self.run_cli().stdout
        self.assertIn("O D O O", out)
        self.assertIn("odoo-dev docs", out)
        self.assertIn("odoo-dev doctor", out)
        self.assertLessEqual(max(map(len, out.splitlines())), 64)
        self.assertLessEqual(len(out.splitlines()), 24)

    def test_grouped_help_and_examples_are_usable_on_small_screens(self):
        overview = self.run_cli("--help", width=48).stdout
        self.assertIn("Seguridad", overview)
        self.assertIn("audit-compose", overview)
        self.assertNotIn("{doctor,", overview)
        for command in ("analyze", "workspace init", "graph", "audit-compose", "call"):
            with self.subTest(command=command):
                page = self.run_cli("help", *command.split(), width=48).stdout
                self.assertIn("Ejemplo", page)
                self.assertLessEqual(max(map(len, page.splitlines())), 48)
                self.assertEqual(page, self.run_cli(*command.split(), "--help", width=48).stdout)

    def test_manual_is_searchable_from_outside_the_checkout(self):
        index = self.run_cli("docs").stdout
        self.assertIn("Diseñar la interfaz", index)
        self.assertNotIn("## Síntoma", index)
        chapter = self.run_cli("docs", "vistas").stdout
        self.assertIn("odoo-dev ux", chapter)
        self.assertNotIn("](media/", chapter)
        self.assertEqual(chapter, self.run_cli("docs", "6").stdout)
        data = json.loads(self.run_cli("docs", "migraciones", "--json").stdout)
        self.assertIn("ClickHouse", data["chapters"][0]["body"])
        self.assertEqual(self.run_cli("docs", "0", code=1).returncode, 1)

    def test_usage_errors_are_actionable_and_machine_readable(self):
        p = self.run_cli("plna", code=2)
        self.assertIn("odoo-dev plan", p.stderr)
        for cmd in (["plan", "ventas", "--record-count", "bad"], ["ux", "ventas"],
                    ["workspace", "init", "demo", "--pg-port", "bad", "-v", "19"],
                    ["gate", "-v", "19", "--unknown", "DO_NOT_ECHO"]):
            p = self.run_cli(*cmd, "--json", code=2)
            self.assertNotIn("DO_NOT_ECHO", p.stderr + p.stdout)
            self.assertFalse(json.loads(p.stdout)["ok"])
            self.assertFalse(p.stderr)
        self.assertEqual(json.loads(p.stdout)["release_status"], "blocked")

    def test_ambiguous_execution_shortcuts_are_rejected(self):
        self.run_cli("test", "./demo", "-v", "19", "--ru", code=2)
        self.run_cli("workspace", "init", "demo", "-v", "19", "--prev", code=2)

    def test_nested_json_is_not_lost(self):
        a = self.run_cli("learn", "--json", "status")
        b = self.run_cli("learn", "status", "--json")
        self.assertEqual(a.stdout, b.stdout)
        self.assertEqual(len(a.stdout.splitlines()), 1)

    def test_readable_results_and_json_are_separate(self):
        for cmd, heading in [(["design", "Reporte de ventas", "-v", "19"], "Evidencia"),
                             (["plan", "Reporte de ventas", "-v", "19"], "Antes de programar"),
                             (["debug", "Error de permisos", "-v", "19"], "Hipótesis"),
                             (["sources"], "Fuentes locales")]:
            with self.subTest(cmd=cmd):
                text = self.run_cli(*cmd, "--text").stdout
                self.assertIn(heading, text)
                self.assertNotIn('":', text)
                data = self.run_cli(*cmd, "--json")
                self.assertIsInstance(json.loads(data.stdout), dict)
                self.assertNotIn("O D O O", data.stdout)
        self.run_cli("plan", "tema", "--json", "--text", code=2)

    def test_safe_menu_and_version(self):
        self.assertIn("Odoo Dev", self.run_cli("--version").stdout)
        self.assertIn("Manual", self.run_cli("menu").stdout)
        self.assertIn("odoo-dev", self.run_cli("help", "menu").stdout)

    def test_options_and_laboratory_preview_are_explicit(self):
        self.assertIn("Vista previa", self.run_cli("help", "test").stdout)
        self.assertIn("Preferencias", self.run_cli("design", "--help").stdout)
        self.assertIn("sin conexión", self.run_cli("reuse", "ventas", "-v", "19", "--text").stdout)
        self.assertIn("Navegación", self.run_cli("ux", "ventas", "-v", "19", "--text").stdout)

    def test_full_human_plan_and_inventory(self):
        self.assertIn("Evidencia", self.run_cli("plan", "Ventas", "-v", "19", "--full", "--text").stdout)
        with tempfile.TemporaryDirectory() as directory:
            addon = Path(directory) / "demo"
            addon.mkdir()
            (addon / "__manifest__.py").write_text("{'version': '19.0.1.0.0'}")
            (addon / "models.py").write_text("class Demo:\n    _name = 'demo.line'\n    name = fields.Char()")
            output = self.run_cli("inspect", directory, "--full", "--text").stdout
            self.assertIn("demo.line", output)
            self.assertIn("name", output)
            self.assertNotIn('"models":', output)

    def test_every_help_example_is_parseable_without_running_it(self):
        import shlex
        from odoo_dev.cli import parser
        from odoo_dev.cli_help import EXAMPLES, GROUPS, children
        root = parser()
        covered = set(" ".join(GROUPS.values()).split())
        self.assertEqual(covered, set(children(root)) - {"scaffold-addon"})
        for name in covered:
            parser_for_command = children(root)[name]
            for action in [name, *(name + " " + sub for sub in children(parser_for_command))]:
                with self.subTest(action=action):
                    example = EXAMPLES.get(action, action)
                    parsed = root.parse_args(shlex.split(example.partition(" < ")[0]))
                    self.assertEqual(parsed.action, name)
