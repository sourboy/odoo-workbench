import io
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from odoo_dev.cli import workbench as wb
from odoo_dev.ux import experience_plan, ux_summary
from odoo_dev.guidance import version_profile


class GuidedMenuTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.folder = self.root / "addons"
        addon = self.folder / "demo"
        addon.mkdir(parents=True)
        (addon / "__manifest__.py").write_text("{'name':'Demo', 'version':'19.0.1.0.0'}")
        self.project = wb.project_at(self.root)
        self.command = Mock()
        self.output = io.StringIO()
        stream = redirect_stdout(self.output)
        stream.__enter__()
        self.addCleanup(stream.__exit__, None, None, None)

    def test_project_and_levels(self):
        self.assertEqual(self.project, (self.root, self.folder, "19.0"))
        self.assertNotIn("Crear", dict(wb.options("1"))["2"])
        self.assertIn("paso", dict(wb.options("2"))["2"])
        self.assertIn("i", dict(wb.options("3")))
        self.assertNotIn("g", dict(wb.options("3")))
        self.assertIn("g", dict(wb.options("4")))
        other = self.folder / "other"
        other.mkdir()
        (other / "__manifest__.py").write_text("{'version':'18.0'}")
        self.assertEqual(wb.project_at(self.root)[2], "")

    def test_business_decision_and_level_change(self):
        with patch.object(wb, "project_at", return_value=self.project), patch.object(
            wb, "select_option", side_effect=["1", "7", "n", "4", "g", "0"]
        ), patch.object(self.command, "main") as main:
            wb.start(self.command)
        self.assertIn("No hay evidencia suficiente", self.output.getvalue())
        self.assertEqual(main.call_args.kwargs["args"][:2], ["graph", "build"])

    def test_junior_creation_requires_confirmation(self):
        with patch("builtins.input", side_effect=["demo_new", "", "demo_new", "sí"]), patch.object(self.command, "main") as main:
            wb.action("2", "2", self.project, self.command)
            main.assert_not_called()
            wb.action("2", "2", self.project, self.command)
            self.assertEqual(main.call_args.kwargs["args"][:2], ["new", str(self.folder / "demo_new")])
        with patch("builtins.input", return_value="../escape"), self.assertRaises(ValueError):
            wb.action("2", "2", self.project, self.command)

    def test_web_review_and_hidden_files(self):
        (self.folder / "demo/index.html").write_text('<img src="demo.jpg">')
        private = self.folder / ".secrets"
        private.mkdir()
        (private / "private.html").write_text("<img>")
        with patch.object(wb, "select_option", return_value="2"):
            wb.action("3", "3", self.project, self.command)
        self.assertIn("index.html", self.output.getvalue())
        self.assertNotIn("private.html", self.output.getvalue())

    def test_site_or_portal_without_backend_example(self):
        for query in ("sitio web de ventas", "portal del cliente"):
            plan = experience_plan(query, "read", version_profile("19"))
            self.assertEqual(plan["module"], "website")
            self.assertNotIn("example", plan)
            self.assertNotIn("sale.sale_order_tree", ux_summary(plan))

    def test_panel_view_for_level(self):
        with patch.object(self.command, "main") as main:
            for level in wb.LEVELS:
                wb.action("b", level, self.project, self.command)
                self.assertEqual("--executive" in main.call_args.kwargs["args"], level == "1")

    def test_numeric_navigation_across_profiles(self):
        keys = ["8", "1", "13", "7", "11", "4", "14", "13", "9", "0"]
        with patch.object(wb, "project_at", return_value=self.project), patch.object(
            wb, "select_option", side_effect=keys
        ), patch.object(wb, "action") as action:
            wb.start(self.command)
        self.assertEqual([c.args[:2] for c in action.call_args_list],
                         [("7", "1"), ("g", "4"), ("i", "4"), ("b", "4")])

    def test_auto_start_only_in_terminal(self):
        from odoo_dev.cli import main
        with patch("sys.stdin.isatty", return_value=True), patch(
            "sys.stdout.isatty", return_value=True
        ), patch.object(wb, "start") as start:
            main([])
            start.assert_called_once()
            with patch("sys.stdin.isatty", return_value=False):
                main([])
            start.assert_called_once()

    def test_back_from_project_picker_and_help(self):
        with patch.object(wb, "project_at", return_value=(*self.project[:2], "")), patch.object(
            wb, "configured_projects", return_value=[]
        ), patch.object(wb, "select_option", side_effect=["2", "10", "0", "12", "0"]), patch.object(
            wb, "help_menu"
        ) as help_menu:
            wb.start(self.command)
        help_menu.assert_called_once_with(self.command)

    def test_status_uses_one_snapshot(self):
        with patch.object(wb, "collect_panel_data", wraps=wb.collect_panel_data) as collect:
            wb.action("1", "4", self.project, self.command)
        collect.assert_called_once()
        self.assertIn("Entrega pendiente", self.output.getvalue())
