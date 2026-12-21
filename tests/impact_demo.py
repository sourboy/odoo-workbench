"""Reproducible Odoo 19 regression. No Docker actions unless explicitly run with --run."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from odoo_dev.impact import analyze_changes


def write(root, relative, text):
    file = root / relative
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8")


def example(root, provider="x_route_code", consumer="x_route_code"):
    for addon, deps, data in (("route_base", ["base"], []), ("route_report", ["route_base"], ["report.xml"])):
        write(root / addon, "__manifest__.py", repr({
            "name": addon, "version": "19.0.1.0.0", "license": "LGPL-3", "depends": deps, "data": data,
        }))
        write(root / addon, "__init__.py", "")
        write(root / addon, "tests/__init__.py", "from . import test_route\n")
    write(root, "route_base/__init__.py", "from . import partner\n")
    write(root, "route_base/partner.py", f'''from odoo import fields, models


class Partner(models.Model):
    _inherit = "res.partner"

    {provider} = fields.Char(default="R-42")
''')
    write(root, "route_base/tests/test_route.py", f'''from odoo.tests import TransactionCase


class TestRoute(TransactionCase):
    def test_default_route(self):
        partner = self.env["res.partner"].create({{"name": "Example"}})
        self.assertEqual(partner.{provider}, "R-42")
''')
    write(root, "route_report/report.xml", f'''<odoo>
    <template id="route_sheet">
        <t t-foreach="docs" t-as="o">
            <span t-field="o.{consumer}"/>
        </t>
    </template>
    <record id="route_action" model="ir.actions.report">
        <field name="name">Route</field>
        <field name="model">res.partner</field>
        <field name="report_type">qweb-html</field>
        <field name="report_name">route_report.route_sheet</field>
    </record>
</odoo>
''')
    write(root, "route_report/tests/test_route.py", '''from odoo.tests import TransactionCase


class TestRouteSheet(TransactionCase):
    def test_render_route(self):
        partner = self.env["res.partner"].create({"name": "Example"})
        html, kind = self.env["ir.actions.report"]._render_qweb_html(
            "route_report.route_action", [partner.id],
        )
        self.assertEqual(kind, "html")
        self.assertIn(b"R-42", html)
''')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", help="Run the trusted example in the local Docker lab.")
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        base, candidate = Path(temp) / "before", Path(temp) / "after"
        example(base)
        for broken in (True, False):
            example(candidate, "x_delivery_code", "x_route_code" if broken else "x_delivery_code")
            impact = analyze_changes(candidate, base, "19", strict=True, run=args.run)
            print(json.dumps(impact, indent=2), flush=True)
            if impact["ok"] == broken or set(impact["test_addons"]) != {"route_base", "route_report"}:
                raise SystemExit("Unexpected change selection or static verdict.")
            if args.run:
                outcomes = {row["addon"]: row["ok"] for row in impact["results"]}
                if outcomes != {"route_base": True, "route_report": not broken}:
                    raise SystemExit("Expected only the stale report to fail, then both to pass.")
                if broken:
                    report = next(row for row in impact["results"] if row["addon"] == "route_report")
                    if "TestRouteSheet.test_render_route" not in report["results"][0]["failed_tests"]:
                        raise SystemExit("The failure must come from the QWeb rendering test.")
