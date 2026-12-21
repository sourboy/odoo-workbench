"""Real CLI, local source trees and evidence policy without importing any addon."""
import io
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from odoo_dev import cli
from odoo_dev.native import verify


def write(folder, file, body):
    path = folder / file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body)


def source(folder, major):
    write(folder, "odoo/release.py", f"version_info = ({major}, 0, 0, FINAL, 0, '')")
    orm = "odoo/orm/models.py" if major >= 19 else "odoo/models.py"
    write(folder, orm, "class BaseModel:\n    def create(self, vals): pass\n" +
          ("    def name_get(self): pass\n" if major < 18 else ""))
    base = folder / "odoo/addons/base"
    write(base, "__manifest__.py", "{}")
    write(base, "__init__.py", "from . import partner\nraise RuntimeError('never import')")
    write(base, "partner.py", """class Partner(models.Model):
    _name = 'res.partner'
    name = fields.Char()
    def open_item(self): pass
""")
    write(base, "unimported.py", "class X:\n    _inherit = 'res.partner'\n    def invented(self): pass")


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.current = self.root / "current"
        self.addon = self.current / "demo"
        self.old = self.root / "old"
        self.old.mkdir()
        self.sources = self.root / "copies"
        self.src = self.sources / "odoo19"
        source(self.src, 19)
        source(self.sources / "old", 17)
        write(self.addon, "__manifest__.py", "{'version':'19.0.1.0.0', 'depends':['base']}")
        write(self.addon, "__init__.py", "from . import models")
        write(self.addon, "models.py", "class Partner(models.Model):\n    _inherit = 'res.partner'")
        env = patch.dict(os.environ, {"ODOO_DEV_SOURCES": str(self.root / "registry.json")})
        env.start()
        self.addCleanup(env.stop)

    def invoke(self, *args, status=0):
        stream = io.StringIO()
        with redirect_stdout(stream):
            try:
                cli.main([*map(str, args), "--json"])
            except SystemExit as exc:
                self.assertEqual(exc.code, status, stream.getvalue()[:350])
            else:
                self.assertEqual(status, 0, stream.getvalue()[:350])
        return json.loads(stream.getvalue())

    def test_super_orm_is_available_but_local_method_cannot_validate_own_parent(self):
        write(self.addon, "models.py", """class Demo(models.Model):
    _name = 'demo.item'
    def create(self, vals):
        return super().create(vals)
    def invented(self):
        return super().invented()
""")
        result = verify("19", source=self.src, project=self.current)
        self.assertEqual([(c["name"], c["status"]) for c in result["checks"]],
                         [("create", "found"), ("invented", "not_found_in_scope")])
        self.assertEqual(result["checks"][0]["definitions"][0]["provider"], "@orm")

    def test_workflow_recommendation_choice_custom_order_and_saved_config(self):
        config = self.root / "team.json"
        data = self.invoke("workflow", "Migrar reporte ClickHouse", "--choose", "report",
                           "--steps", "inspect,measure,render", "--save", config)
        self.assertEqual(data["recommended"], "migration")
        self.assertEqual(data["workflow"], "report")
        self.assertIn("bigdata", data["options"])
        plan = self.invoke("plan", "Recalcular millones de filas", "-v", 19, "--config", config)
        self.assertEqual(plan["workflow"]["steps"], ["inspect", "measure", "render"])
        self.assertEqual(plan["workflow"]["recommended"], "bigdata")
        self.invoke("workflow", "--save", config, status=1)
        self.invoke("workflow", "--steps", "inspect,gate,exec", status=1)
        self.invoke("workflow", "--choose", "fake", status=1)

    def test_registry_and_missing_or_wrong_source(self):
        missing = self.invoke("verify", "-v", 18, "--model", "res.partner", status=1)
        self.assertIn("git clone --branch 18.0", missing["error"])
        self.invoke("sources", self.sources)
        self.assertFalse(Path(os.environ["ODOO_DEV_SOURCES"]).exists())
        found = self.invoke("sources", self.sources, "--register")
        self.assertEqual(set(found["sources"]), {"17.0", "19.0"})
        self.assertTrue(self.invoke("sources", "-v", 19)["registered"])
        self.invoke("sources", "-v", 18, status=1)
        self.invoke("verify", "-v", 17, "--source", self.src, "--model", "res.partner", status=1)
        self.invoke("verify", "-v", 19, "--from-version", 18, "--model", "res.partner", status=1)

    def test_native_direct_migration_and_unimported_code(self):
        self.invoke("sources", self.sources, "--register")
        data = self.invoke("verify", "-v", 19, "--from-version", 17, "--model", "res.partner",
                           "--method", "name_get", "--field", "name", status=1)
        self.assertEqual(data["migration"]["differences"], [
            {"model": "res.partner", "name": "name_get", "kind": "method", "before": ["(self)"], "after": []}])
        self.assertEqual(data["checks"][2]["definitions"][0]["contract"], "Char")
        self.assertEqual(data["checks"][2]["definitions"][0]["line"], 3)
        self.invoke("verify", "-v", 19, "--model", "res.partner", "--method", "invented", status=1)

    def test_automatic_checks_python_xml_and_aliases(self):
        write(self.addon, "__manifest__.py", "{'depends':['base'],'data':['view.xml']}")
        write(self.addon, "models.py", """class Partner(models.Model):
    _inherit = 'res.partner'
    total = fields.Float(compute='_missing_compute')
    @api.depends('invented_input')
    def check(self):
        p = self.env['res.partner']
        p.open_itm()
        for row in self:
            row.no_such_field
""")
        write(self.addon, "view.xml", """<odoo><record model="ir.ui.view" id="view">
        <field name="model">res.partner</field><field name="arch" type="xml">
        <form><field name="bad_name"/><button type="object" name="open_item"/></form></field></record></odoo>""")
        data = self.invoke("verify", self.current, "-v", 19, "--source", self.src, status=1)
        issues = {r["name"]: r for r in data["checks"] if r["status"] != "found"}
        self.assertEqual(set(issues), {"bad_name", "open_itm", "no_such_field", "invented_input", "_missing_compute"})
        self.assertIn("open_item", issues["open_itm"]["similar_names"])

    def test_sibling_extension_requires_dependency(self):
        write(self.current, "bridge/__manifest__.py", "{'depends':['base']}")
        write(self.current, "bridge/__init__.py", "class X:\n    _inherit = 'res.partner'\n    route = fields.Char()")
        write(self.addon, "models.py", "class X:\n    _inherit = 'res.partner'\n    def show(self): return self.route")
        self.invoke("verify", self.current, "-v", 19, "--source", self.src, status=1)
        write(self.addon, "__manifest__.py", "{'depends':['bridge']}")
        self.assertTrue(self.invoke("verify", self.current, "-v", 19, "--source", self.src)["ok"])

    def test_volume_risk_uses_declared_rows_without_claiming_measurements(self):
        write(self.addon, "models.py", """class Move(models.Model):
    _inherit = 'account.move.line'
    x_amount = fields.Float(store=True, compute='_compute_amount')
    @api.depends('debit')
    def _compute_amount(self):
        return self.search([])
""")
        data = self.invoke("risk", self.current, "-v", 19, "--record-count", 20000000, "--strict", status=1)
        self.assertEqual(data["declared_records"], 20000000)
        self.assertIsNone(data["affected_rows"])
        self.assertEqual(data["level"], "high")
        self.assertIn("load", data["required_evidence"])
        self.assertIn("backfill", data["required_evidence"])
        self.assertGreater(len(data["steps"]["recompute"]), 4)
        self.assertTrue(any("20,000,000" in s for s in data["steps"]["volume"]))
        self.invoke("risk", self.current, "-v", 19, "--record-count", -1, status=1)

    def test_risk_change_scope_filestore_and_database(self):
        import shutil
        shutil.copytree(self.current, self.old, dirs_exist_ok=True)
        write(self.addon, "store.py", "def cleanup(self):\n    self.env['ir.attachment'].unlink()\n")
        write(self.addon, "move.sql", "ALTER TABLE demo DROP COLUMN old")
        write(self.current, "report/__manifest__.py", "{'depends':['demo']}")
        write(self.old, "report/__manifest__.py", "{'depends':['demo']}")
        result = self.invoke("risk", self.current, "-v", 19, "--before", self.old, "--strict", status=1)
        self.assertEqual(result["level"], "critical")
        self.assertEqual(result["impact_chains"]["report"], ["demo", "report"])
        self.assertTrue({"attachments", "restore", "integrity"} <= set(result["required_evidence"]))
        self.assertIn("filestore", result["steps"])

    def gate_args(self):
        return ["gate", self.current, "-v", 19, "--source", self.src, "--artifact", "sha256:" + "f"*64]

    def evidence(self, report):
        import time
        metrics = {"rows": 10000, "peak_mib": 200, "budget_mib": 250, "p95_ms": 80, "budget_ms": 100}
        stage = {"tests": 1, "ok": True, "exit_code": 0, "observed_series": "19.0",
                 "errors_in_log": False, "failed_tests": []}
        return {"fingerprint": report["fingerprint"], "issued_at": int(time.time()),
                "checks": {k: {"status": "passed", "reference": "ci/run/123", **metrics}
                           for k in report["request"]["checks"]},
                "tests": {"demo": {"install": stage.copy(), "upgrade": stage.copy()}}}

    def sign(self, payload):
        from odoo_dev.gate import canonical
        import hmac
        key = os.environ["ODOO_DEV_GATE_KEY"].encode()
        signature = hmac.new(key, canonical(payload), "sha256").hexdigest()
        path = self.root / "evidence.json"
        path.write_text(json.dumps({"payload": payload, "hmac_sha256": signature}))
        return path

    def test_missing_controls_cannot_be_disabled_by_steps(self):
        config = self.root / "custom.json"
        self.invoke("workflow", "--choose", "feature", "--steps", "implement", "--save", config)
        write(self.addon, "storage.py", "def clear(folder): shutil.rmtree(folder)")
        result = self.invoke(*self.gate_args(), "--config", config, status=1)
        self.assertEqual(result["release_status"], "blocked")
        self.assertTrue({"attachments", "risk_approval", "restore", "security", "staging"}
                        <= set(result["request"]["checks"]))
        self.assertEqual(self.invoke(*self.gate_args(), "--workflow", "migration", status=1)["release_status"], "blocked")
        self.assertEqual(self.invoke("gate", self.current, "-v", 20, status=1)["release_status"], "blocked")

    def test_global_acl_blocks_even_with_short_workflow(self):
        config = self.root / "custom.json"
        self.invoke("workflow", "--choose", "feature", "--steps", "implement", "--save", config)
        write(self.addon, "security/ir.model.access.csv",
              "id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\n"
              "demo,Demo,base.model_res_partner,,1,1,0,0\n")
        result = self.invoke(*self.gate_args(), "--config", config, status=1)
        self.assertTrue(any("odoo-dev security" in e for e in result["errors"]))
        self.assertEqual(result["release_status"], "blocked")
        audit = self.invoke("analyze", self.current, "-v", 19, "--source", self.src, status=1)
        item = next(a for a in audit["actions"] if a["code"] == "security")
        self.assertEqual(item["priority"], "P0")

    def test_connected_review_private_outputs_and_local_default(self):
        vault = self.root / "notes"
        (vault / ".obsidian").mkdir(parents=True)
        dashboard = self.root / "map.html"
        args = ["analyze", self.current, "-v", 19, "--source", self.src, "--workflow", "bigdata",
                "--record-count", 300000]
        with patch("http.client.HTTPSConnection") as network:
            result = self.invoke(*args, "--obsidian", vault, "--dashboard", dashboard)
            network.assert_not_called()
        self.assertEqual(result["engineering"]["flujo"], "bigdata")
        self.assertEqual(result["coverage"], {"addons": 1, "with_tests": 0, "runtime": "not-run"})
        self.assertIn("load", [row["code"] for row in result["actions"]])
        self.assertIn("res.partner", dashboard.read_text())
        self.assertNotIn("res.partner", (vault / result["obsidian"]["note"]).read_text())
        self.assertEqual(dashboard.stat().st_mode & 0o777, 0o600)
        self.assertEqual(result["release_status"], "blocked")
        self.assertEqual(self.invoke(*args, "--dashboard", dashboard, status=1)["release_status"], "blocked")
        self.assertEqual(self.invoke(*args, "--dashboard", self.current / "bad.html", status=1)["release_status"], "blocked")

    def test_gate_positive_and_negative_evidence(self):
        import secrets
        args = [*self.gate_args(), "--workflow", "bigdata"]
        report = self.invoke(*args, status=1)
        with patch.dict(os.environ, {"ODOO_DEV_GATE_KEY": secrets.token_hex(32)}):
            good = self.evidence(report)
            path = self.sign(good)
            self.assertEqual(self.invoke(*args, "--evidence", path)["release_status"], "checks_passed")
            for mutate in (lambda p: p.update(issued_at=1),
                           lambda p: p["checks"].pop("security"),
                           lambda p: p["checks"]["load"].update(peak_mib=300),
                           lambda p: p["checks"]["staging"].update(status="skipped"),
                           lambda p: p["tests"]["demo"]["install"].update(tests=0),
                           lambda p: p["tests"]["demo"]["upgrade"].update(observed_series="18.0")):
                payload = self.evidence(report)
                mutate(payload)
                self.invoke(*args, "--evidence", self.sign(payload), status=1)
            self.sign(good)
            path.write_text(path.read_text().replace("ci/run", "edited"))
            self.invoke(*args, "--evidence", path, status=1)
            self.sign(good)
            write(self.addon, "new.js", "const version = 1")
            result = self.invoke(*args, "--evidence", path, status=1)
            self.assertNotEqual(result["fingerprint"], report["fingerprint"])

    def test_migration_gate_rechecks_both_sources(self):
        import shutil
        self.invoke("sources", self.sources, "--register")
        shutil.copytree(self.current, self.old, dirs_exist_ok=True)
        write(self.old, "demo/__manifest__.py", "{'version':'17.0.1.0.0','depends':['base']}")
        write(self.old, "demo/models.py", "class X:\n    _inherit = 'res.partner'\n    def old(self): return self.name_get()")
        result = self.invoke(*self.gate_args(), "--from-version", 17, "--before", self.old, status=1)
        self.assertIn("migration", result["request"]["checks"])
        self.assertNotEqual(result["request"]["previous_source"], result["request"]["source"])
        self.assertEqual(result["unresolved"], 0)

    def test_install_assistant_and_cancel_before_docker(self):
        self.invoke("sources", self.sources, "--register")
        stream = io.StringIO()
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", side_effect=["", "bigdata", "", "n", "", "n"]), redirect_stdout(stream):
            cli.main(["setup"])
        self.assertIn("17.0", stream.getvalue())
        self.assertIn("19.0", stream.getvalue())
        self.assertIn("recomendado", stream.getvalue())
        diagnostics = io.StringIO()
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", side_effect=["", "", "n", "n"]), \
                patch("odoo_dev.lab.test_addon") as run, redirect_stdout(stream), redirect_stderr(diagnostics):
            with self.assertRaises(SystemExit):
                cli.main(["test", str(self.addon), "-v", "19", "--run"])
            run.assert_not_called()
        self.assertIn("cancelada", diagnostics.getvalue())
        self.assertNotIn("cancelada", stream.getvalue())

    def test_guard_versions_no_override_no_overwrite(self):
        import ast
        from defusedxml import ElementTree
        for v in (17, 18, 19):
            root = self.root / f"v{v}"
            result = self.invoke("guard", root, "-v", v)
            addon = Path(result["path"])
            self.assertFalse(result["installed"])
            self.assertTrue(self.invoke("review", addon, "-v", v, "--strict")["ok"])
            arch = ElementTree.fromstring((addon / "views/guard.xml").read_text())
            self.assertEqual(len(arch.findall(".//button[@name='action_odoo_dev_setup']")), 3)
            tree = ast.parse((addon / "wizard.py").read_text())
            self.assertNotIn("button_immediate_install", [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)])
            self.invoke("guard", root, "-v", v, status=1)
        self.invoke("guard", self.root, "-v", 20, status=1)

    def test_guard_receipt_only_after_signed_evidence(self):
        import secrets
        from odoo_dev.checksums import tree_hash
        directory = self.root / "approvals"
        args = [*self.gate_args(), "--receipt-dir", directory]
        report = self.invoke(*args, status=1)
        self.assertFalse(directory.exists())
        with patch.dict(os.environ, {"ODOO_DEV_GATE_KEY": secrets.token_hex(32)}):
            proof = self.sign(self.evidence(report))
            self.invoke(*args, "--evidence", proof)
            doc = json.loads((directory / "demo.json").read_text())
            self.assertEqual(doc["sha256"], tree_hash(self.addon))
            self.assertEqual(doc["fingerprint"], report["fingerprint"])
            self.assertNotIn(os.environ["ODOO_DEV_GATE_KEY"], str(doc))
            self.invoke(*args, "--evidence", proof, status=1)
