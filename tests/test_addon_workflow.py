import json
import tempfile
import unittest
from pathlib import Path

from odoo_skills_mcp import server
from odoo_skills_mcp.addon_validation import validate_addon
from odoo_skills_mcp.scaffold import addon_files


def write_scaffold(root, version):
    for name, text in addon_files(root.name, str(version)).items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


class AddonWorkflowTests(unittest.TestCase):
    def test_scaffold_passes_static_checks_for_all_supported_series(self):
        for major in range(15, 21):
            with self.subTest(major=major), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "example_items"
                write_scaffold(root, major)
                self.assertEqual(validate_addon(root, str(major))["findings"], [])
                view = (root / "views/item_views.xml").read_text()
                self.assertEqual("<chatter/>" in view, major >= 18)

    def test_v20_security_and_grouping_have_separate_contracts(self):
        files = addon_files("example_items", "20.0")
        self.assertNotIn("security/item_rules.xml", files)
        self.assertNotIn("security/ir.model.access.csv", files)
        self.assertIn("group_id/id,operation,domain", files["security/ir.access.csv"])
        self.assertIn("privilege_id", files["security/groups.xml"])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "example_items"
            write_scaffold(root, 19)
            rules = {item["rule"] for item in validate_addon(root, "20")["findings"]}
            self.assertTrue({"acl.series", "xml.legacy_access"} <= rules)
        compare = json.loads(server.check_version_compatibility("read_group", "19", "20"))
        self.assertIn("dictionary", compare["versions"]["19.0"])
        self.assertIn("tuple", compare["versions"]["20.0"])
        self.assertIn("Owl 3", json.loads(server.check_version_compatibility("OWL", "20"))["versions"]["20.0"])

    def test_old_list_view_in_newer_branch_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "example_items"
            write_scaffold(root, 16)
            report = validate_addon(root, "19")
            self.assertFalse(report["ok"])
            self.assertTrue({"xml.list", "xml.view_mode", "xml.group_category"}
                            <= {item["rule"] for item in report["findings"]})

    def test_repaired_filters_and_search(self):
        self.assertIn("security", server.get_odoo_rules("security"))
        self.assertIn("anti-patterns.md", server.get_anti_patterns("all"))
        self.assertNotIn("**testing**", server.get_audit_checklist("security"))
        self.assertIn("core/odoo_new_application", server.find_skill_for_task("Crear un módulo desde cero"))
        self.assertIn("core/odoo_translation", server.find_skill_for_task("Traducir textos en Python y XML i18n"))
        self.assertIn("models/odoo_multi_company", server.find_skill_for_task("Error de acceso ir.rule multiempresa"))
        self.assertNotIn("odoo_debugging", server.find_skill_for_task("Evitar error de duplicados"))

    def test_blueprint_routes_ux_and_section_resolves_reference(self):
        plan = json.loads(server.get_development_blueprint("reporte contable", "18", operation="report"))
        self.assertIn("Pivot", plan["experience"]["entry_view"])
        self.assertIsInstance(plan["task_skills"], list)
        result = server.get_skill_section("views/odoo_user_experience", "Aviso breve", "18")
        self.assertIn("display_notification", result)
        self.assertIn("references/feedback.md", result)
        self.assertNotIn('"tag": "display_notification"', server.get_skill_section(
            "views/odoo_user_experience", "Aviso breve", "17"))
