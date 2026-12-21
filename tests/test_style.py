"""Unit tests for native OCA style checks (odoo-dev style)."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from odoo_dev import cli
from odoo_dev.style import style_review


class StyleReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        env = patch.dict(os.environ, {
            "HOME": str(self.root),
            "NO_COLOR": "1",
            "ODOO_DEV_SOURCES": str(self.root / "sources.json"),
        })
        env.start()
        self.addCleanup(env.stop)

    def invoke(self, *args, status=0):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stderr(err), redirect_stdout(out), patch("sys.stdin", io.StringIO("")):
            try:
                cli.main(list(map(str, args)))
            except SystemExit as exc:
                self.assertEqual(exc.code, status, (err.getvalue() + out.getvalue())[:300])
            else:
                self.assertEqual(status, 0, out.getvalue()[:300])
        return out.getvalue(), err.getvalue()

    def test_detects_manifest_python_and_xml_oca_defects(self):
        addon = self.root / "bad_mod"
        (addon / "models").mkdir(parents=True)
        (addon / "views").mkdir(parents=True)
        (addon / "tests").mkdir(parents=True)
        (addon / "__manifest__.py").write_text(
            "{\n"
            "  'name': 'Bad Mod',\n"
            "  'version': '19.0.1.0.0',\n"
            "  'author': 'My Company',\n"
            "  'depends': ['base', 'base'],\n"
            "  'data': ['views/a.xml', 'views/a.xml'],\n"
            "}\n",
            encoding="utf-8",
        )
        (addon / "models" / "item.py").write_text(
            "from odoo import _, api, fields, models\n"
            "from odoo.osv import expression\n"
            "class BadItem(models.Model):\n"
            "    _name = 'bad.item'\n"
            "    when = fields.Datetime(default=fields.Datetime.now())\n"
            "    def create(self, vals):\n"
            "        print('debug')\n"
            "        msg = _(f'Hello {vals}')\n"
            "        try:\n"
            "            self.env.cr.rollback()\n"
            "        except:\n"
            "            pass\n"
            "        try:\n"
            "            return super().create(vals)\n"
            "        except ValueError:\n"
            "            pass\n",
            encoding="utf-8",
        )
        (addon / "views" / "a.xml").write_text(
            "<odoo>\n"
            "  <data>\n"
            "    <record id='v_dup' model='ir.ui.view'>\n"
            "      <field name='name'>bad</field>\n"
            "      <field name='model'>bad.item</field>\n"
            "      <field name='arch' type='xml'>\n"
            "        <xpath expr=\"//field[@string='Name']\" position='replace'/>\n"
            "      </field>\n"
            "    </record>\n"
            "    <record id='v_dup' model='ir.ui.view'>\n"
            "      <field name='name'>empty</field>\n"
            "      <field name='model'>bad.item</field>\n"
            "      <field name='arch' type='xml'/>\n"
            "    </record>\n"
            "  </data>\n"
            "</odoo>\n",
            encoding="utf-8",
        )
        # Test files should not trigger print/osv noise.
        (addon / "tests" / "test_bad.py").write_text("print('test output ok')\n", encoding="utf-8")

        report = style_review(addon, "19.0")
        rules = {f["rule"] for f in report["findings"]}
        self.assertFalse(report["ok"])
        for expected in (
            "style.manifest.license",
            "style.manifest.author",
            "style.manifest.depends_duplicate",
            "style.manifest.data_duplicate",
            "style.py.osv_import",
            "style.py.model_description",
            "style.py.default_call",
            "style.py.create_multi",
            "style.py.print",
            "style.py.translation_format",
            "style.py.cr_rollback",
            "style.py.bare_except",
            "style.py.except_pass",
            "style.xml.deprecated_data_tag",
            "style.xml.xpath_string",
            "style.xml.xpath_replace",
            "style.xml.duplicate_id",
            "style.xml.empty_arch",
        ):
            self.assertIn(expected, rules)
        self.assertFalse(any("tests/" in f["file"] for f in report["findings"]))

    def test_clean_oca_addon_passes_strict_with_zero_findings(self):
        addon = self.root / "clean_mod"
        (addon / "models").mkdir(parents=True)
        (addon / "views").mkdir(parents=True)
        (addon / "__manifest__.py").write_text(
            "{\n"
            "  'name': 'Clean Mod',\n"
            "  'version': '19.0.1.0.0',\n"
            "  'author': 'Acme ERP Team',\n"
            "  'license': 'LGPL-3',\n"
            "  'depends': ['base'],\n"
            "  'data': ['views/item_views.xml'],\n"
            "}\n",
            encoding="utf-8",
        )
        (addon / "models" / "item.py").write_text(
            "import logging\n"
            "from odoo import _, api, fields, models\n"
            "_logger = logging.getLogger(__name__)\n"
            "class CleanItem(models.Model):\n"
            "    _name = 'clean.item'\n"
            "    _description = 'Clean Item'\n"
            "    name = fields.Char(required=True)\n"
            "    when = fields.Datetime(default=fields.Datetime.now)\n"
            "    @api.model_create_multi\n"
            "    def create(self, vals_list):\n"
            "        _logger.info('Creating %s items', len(vals_list))\n"
            "        return super().create(vals_list)\n"
            "    def action_warn(self):\n"
            "        return _('Item %s ready', self.name)\n",
            encoding="utf-8",
        )
        (addon / "views" / "item_views.xml").write_text(
            "<odoo>\n"
            "  <record id='clean_item_view_list' model='ir.ui.view'>\n"
            "    <field name='name'>clean.item.list</field>\n"
            "    <field name='model'>clean.item</field>\n"
            "    <field name='arch' type='xml'>\n"
            "      <list><field name='name'/></list>\n"
            "    </field>\n"
            "  </record>\n"
            "</odoo>\n",
            encoding="utf-8",
        )

        out, _ = self.invoke("style", addon, "-v", "19", "--strict", "--json")
        data = json.loads(out)
        self.assertTrue(data["ok"])
        self.assertEqual(data["findings"], [])

    def test_warnings_pass_normal_and_fail_strict(self):
        addon = self.root / "warn_mod"
        (addon / "models").mkdir(parents=True)
        (addon / "__manifest__.py").write_text(
            "{'name': 'Warn Mod', 'version': '18.0.1.0.0', 'author': 'Team', 'license': 'LGPL-3', 'depends': ['base']}\n",
            encoding="utf-8",
        )
        (addon / "models" / "x.py").write_text("print('only a warning')\n", encoding="utf-8")

        normal = json.loads(self.invoke("style", addon, "-v", "18", "--json")[0])
        self.assertTrue(normal["ok"])
        self.assertEqual(normal["warnings"], 1)

        strict = json.loads(self.invoke("style", addon, "-v", "18", "--strict", "--json", status=1)[0])
        self.assertFalse(strict["ok"])


if __name__ == "__main__":
    unittest.main()
