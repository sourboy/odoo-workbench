"""Offline checks for client-side constraints and source-specific UX advice."""
import json
from pathlib import Path
import tempfile
import unittest

from defusedxml import ElementTree

from odoo_dev.addon_validation import validate_addon
from odoo_dev.api import get_code_examples, get_development_blueprint
from odoo_dev.guidance import version_profile
from odoo_dev.risk import assess_risk
from odoo_dev.scaffold import addon_files
from odoo_dev.ux import catalog, experience_plan, widget_info


class UserExperienceTests(unittest.TestCase):
    def test_fragments_exposed_to_agents_belong_to_the_requested_series(self):
        for major in range(15, 21):
            examples = get_code_examples("views/odoo_user_experience", "", str(major))
            self.assertEqual('widget="remaining_days"' in examples, major < 20)
            self.assertEqual('widget="selection_badge"' in examples, major < 20)
            for widget in ("relative_date", "badges_selection", "badges_many2one"):
                self.assertEqual(f'widget="{widget}"' in examples, major == 20)

    def test_generated_reference_does_not_block_create_before_sequence(self):
        for major in range(15, 21):
            files = addon_files("demo_ux", str(major))
            arch = ElementTree.fromstring(files["views/item_views.xml"])
            ref = arch.find(".//form//field[@name='reference']")
            self.assertEqual((ref.get("readonly"), ref.get("required")), ("1", "0"))
            self.assertIn("reference = fields.Char(required=True", files["models/item.py"])

    def test_series_matrix_and_native_examples(self):
        for major in range(15, 21):
            profile = version_profile(str(major))
            release = catalog()[str(major)]
            for name in release["widgets"]:
                row = widget_info(major, name)
                self.assertEqual(row["status"], "source_reviewed")
                self.assertTrue(row["types"] and row["line"] > 0)
                self.assertRegex(row["sha256"], "^[a-f0-9]{64}$")
            for task in ("facturas", "ventas", "CRM", "tareas", "inventario", "contactos", "account.move.line"):
                for view in ("list", "form", "kanban", "calendar", "pivot", "graph", "search", "wizard"):
                    with self.subTest(major=major, task=task, view=view):
                        out = experience_plan(task, "read", profile, view=view)
                        self.assertEqual(out["status"], "guidance")
                        self.assertEqual(out["list_root"], "tree" if major < 18 else "list")
                        self.assertEqual(out["kanban_template"], "kanban-box" if major < 18 else "card")
                        self.assertIn(out["example"]["file"], release["files"])
                        self.assertIn(".", out["example"]["xmlid"])
                        if view == "wizard":
                            self.assertEqual(out["example"]["model"], "sale.advance.payment.inv")
                        if view in ("calendar", "pivot", "graph", "search"):
                            self.assertEqual(out["widgets"], [])
                        if task == "account.move.line" and view == "list":
                            self.assertEqual(out["example"]["model"], task)
                            self.assertEqual([w["name"] for w in out["widgets"]], ["monetary"])

    def test_compatibility_is_scoped_to_the_version(self):
        for name, field, first in [("image", "many2one", 18), ("monetary", "integer", 19),
                                   ("many2many_tags", "one2many", 19), ("selection_badge", "many2one", 16)]:
            self.assertEqual(widget_info(first - 1, name, field)["status"], "type_mismatch")
            self.assertEqual(widget_info(first, name, field)["status"], "source_reviewed")
        self.assertEqual(widget_info(20, "selection_badge", "many2one")["alternative"], "badges_many2one")
        self.assertEqual(widget_info(20, "remaining_days")["alternative"], "relative_date")
        self.assertEqual(widget_info(15, "badges_many2one")["alternative"], "radio")
        self.assertEqual(widget_info(17, "custom_foo")["status"], "not_in_catalog")
        self.assertEqual(widget_info(20, "badges_selection", "many2one")["status"], "type_mismatch")

    def test_blueprint_and_field_specific_guidance(self):
        plan = json.loads(get_development_blueprint("cobranza de facturas", "20", view_type="list"))
        ux = plan["experience"]
        self.assertIn("relative_date", [w["name"] for w in ux["widgets"]])
        self.assertEqual(ux["example"]["xmlid"], "account.view_invoice_tree")
        self.assertEqual(experience_plan("CRM", "read", None)["status"], "missing_series")
        profile = version_profile("18")
        self.assertEqual(experience_plan("tareas", "read", profile)["view"], "kanban")
        self.assertEqual(experience_plan("informe de stock", "read", profile)["view"], "pivot")
        self.assertEqual(experience_plan("res.partner", "read", profile)["module"], "base")
        self.assertEqual(experience_plan("", "read", profile, field_type="Monetary")["widgets"][0]["name"], "monetary")
        self.assertEqual(experience_plan("", "read", profile, view="form", widget="handle")["status"], "requires_review")
        self.assertEqual(experience_plan("", "read", profile, view="graph", widget="badge")["status"], "requires_review")
        self.assertIn("widget_note", experience_plan("stock", "read", profile, field_type="binary"))
        self.assertIn("error", json.loads(get_development_blueprint("ventas", "20", view_type="unknown")))

    def test_review_widgets_and_creation_regression(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "demo_ux"
            for name, body in addon_files(root.name, "20").items():
                file = root / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(body)
            view = root / "views/item_views.xml"
            self.assertFalse(any(x["rule"] == "xml.readonly_required" for x in validate_addon(root, "20")["findings"]))
            view.write_text(view.read_text().replace('required="0"', '').replace(
                '<field name="reference"/>', '''<field name="reference" widget="monetary"/>
                <field name="name" widget="remaining_days"/>
                <field name="name" widget="my_provider"/>
                <field name="lines"><list><field name="name" widget="monetary"/></list></field>'''))
            found = validate_addon(root, "20")["findings"]
            rules = [x["rule"] for x in found]
            self.assertEqual(rules.count("xml.widget_type"), 1)
            self.assertTrue({"xml.widget_series", "xml.widget_provider", "xml.readonly_required"} <= set(rules))
            self.assertTrue(all(x["severity"] == "warning" for x in found if x["rule"].startswith("xml.widget")))
            risk = assess_risk(Path(td), "20")
            self.assertIn("ux", risk["required_evidence"])
            self.assertIn("demo_ux/views/item_views.xml", risk["ui_files"])

    def test_local_match_drift_and_orm_defaults(self):
        from hashlib import sha256
        from unittest.mock import patch
        from odoo_dev.native import Index
        from odoo_dev.ux import view_warnings

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            release = catalog()["18"]
            key = release["widgets"]["monetary"]["path"]
            files = {key: "example", "odoo/release.py": "version_info = (18, 0, 0, FINAL, 0, '')",
                     "odoo/models.py": """class MetaModel(type):
    def init(self):
        add_default('create_date', fields.Datetime())
class BaseModel: pass
class Example(models.Model):
    _name = 'x.item'
class Manual(models.Model):
    _name = 'x.manual'
    _log_access = False
""", "odoo/addons/base/__init__.py": "", "odoo/addons/base/__manifest__.py": "{}"}
            for name, text in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text)
            with patch.dict(release["files"], {key: sha256(b"example").hexdigest()}):
                self.assertEqual(widget_info(18, "monetary", source=root)["status"], "local_match")
                (root / key).write_text("changed")
                self.assertEqual(widget_info(18, "monetary", source=root)["status"], "verify_local")
                with self.assertRaises(ValueError):
                    widget_info(17, "monetary", source=root)
            index = Index("18", root, {})
            self.assertIn(("x.item", "field", "create_date"), index.members)
            self.assertNotIn(("x.manual", "field", "create_date"), index.members)
            arch = ElementTree.fromstring('<field><kanban><templates><t t-name="kanban-box"/></templates></kanban></field>')
            self.assertEqual(list(view_warnings(arch, "x.item", {}, 17)), [])
            self.assertEqual(next(view_warnings(arch, "x.item", {}, 18))[0], "xml.kanban_template")
