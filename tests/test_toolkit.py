"""Test public toolkit contracts also in a wheel installed without either SDK."""
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from odoo_dev import api, cli, lab
from odoo_dev.project import inspect_project, review_project
from odoo_dev.scaffold import addon_files


def write_addon(root, version="19"):
    for name, value in addon_files(root.name, version).items():
        path = root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(value)


class ToolkitTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.addon = self.root / "test_items"

    def invoke(self, *args, status=0):
        stream = io.StringIO()
        with redirect_stdout(stream):
            try:
                cli.main([*map(str, args), "--json"])
            except SystemExit as exc:
                self.assertEqual(exc.code, status)
            else:
                self.assertEqual(status, 0)
        return json.loads(stream.getvalue())

    def test_no_adapter_imports_for_core_or_legacy_cli(self):
        for module in ("odoo_dev", "odoo_skills_mcp"):
            code = f"""
import sys, runpy
sys.modules['mcp'] = None
sys.modules['docker'] = None
sys.argv = ['{module}', 'plan', 'Reporte contable', '-v', '19', '--json']
runpy.run_module('{module}', run_name='__main__')
"""
            proc = subprocess.run([sys.executable, "-I", "-c", code], check=True, capture_output=True,
                                  text=True, cwd=self.root, timeout=20)
            self.assertEqual(json.loads(proc.stdout)["version"], "19.0")

    def test_registry_and_structured_errors(self):
        self.assertEqual(set(self.invoke("tools")), set(api.OPERATIONS))
        self.assertNotIn("test_addon", api.OPERATIONS)
        self.assertIn("odoo-dev", self.invoke("instructions"))
        self.assertIn("error", self.invoke("call", "get_bigdata_decision", '{"record_count":true}', status=1))
        self.assertIn("error", self.invoke("call", "list_skills", '{"extra":1}', status=1))
        self.assertIn("error", self.invoke("plan", "Reporte", "-v", "20.1", status=1))
        self.assertIn("error", self.invoke("read", "unknown", status=1))

    def test_small_plan_and_full_api_agree(self):
        base = ["plan", "Reporte Excel", "-v", "19", "--operation", "report"]
        brief = self.invoke(*base)
        full = self.invoke(*base, "--full")
        self.assertEqual(brief["skills"], [s["path"] for s in full["task_skills"]])
        self.assertIn("report_xlsx", brief["reuse"])
        self.assertEqual(brief["challenge"], full["challenge"])
        release = self.invoke(*base, "--workflow", "release")
        self.assertNotEqual(brief["challenge"], release["challenge"])
        self.assertIn("pipeline", release["challenge"]["green"])
        self.assertLess(len(json.dumps(brief)), len(json.dumps(full)))
        self.assertEqual(full, json.loads(api.get_development_blueprint("Reporte Excel", "19", 0, "report", include_stages=True)))

    def test_cli_scaffold_no_overwrite_all_series(self):
        for major in range(15, 21):
            path = self.root / f"example_{major}"
            self.invoke("scaffold", path, "-v", major)
            self.assertTrue(self.invoke("review", path, "-v", major, "--strict")["ok"])
            self.assertTrue(self.invoke("validate-addon", path, "-v", major)["ok"])
            self.assertIn("error", self.invoke("scaffold-addon", path, "-v", major, status=1))

    def test_inspect_static_evidence_and_symbols(self):
        write_addon(self.addon)
        (self.root / "odoo").mkdir()
        (self.root / "odoo/release.py").write_text("version_info = (18, 0, FINAL, 0)")
        (self.root / "compose.yml").write_text("services:\n  db:\n    image: postgres:17\n    secret: NEVER_SHOW")
        result = self.invoke("inspect", self.root, "--full")
        self.assertIsNone(result["runtime_version"])
        self.assertIsNone(result["installed_addons"])
        self.assertTrue(result["mixed_series"])
        self.assertIn("view_item_form", result["addons"][0]["views"])
        self.assertEqual(result["addons"][0]["models"][0]["_name"], ["test_items.item"])
        self.assertIn("postgres", result["infrastructure"][0]["signals"])
        self.assertNotIn("NEVER_SHOW", json.dumps(result))
        self.assertFalse(self.invoke("review", self.root, "-v", 19, status=1)["ok"])

    def test_no_manifest_execution_or_symlink_following(self):
        external = self.root / "outside"
        write_addon(external)
        self.addon.mkdir()
        (self.addon / "link").symlink_to(external, target_is_directory=True)
        marker = self.root / "executed"
        (self.addon / "__manifest__.py").write_text(f"open({str(marker)!r}, 'w')")
        self.assertEqual(inspect_project(self.addon)["addon_count"], 0)
        self.assertFalse(review_project(self.addon, "19")["ok"])
        self.assertFalse(marker.exists())
        (self.addon / "__manifest__.py").unlink()
        self.assertEqual(inspect_project(self.addon)["addon_count"], 0)

    def test_duplicate_names_and_cycles(self):
        for name, dep in [("first", "second"), ("second", "first")]:
            dest = self.root / name
            dest.mkdir()
            (dest / "__manifest__.py").write_text(repr({"depends": [dep]}))
        self.assertIn("cycle", inspect_project(self.root)["problems"][0])
        write_addon(self.root / "other" / "first")
        result = review_project(self.root, "19")
        self.assertIn("project.duplicate", [f["rule"] for f in result["findings"]])

    def test_review_covers_addons_outside_compact_inventory(self):
        for i in range(13):
            write_addon(self.root / f"sample_{i:02d}")
        (self.root / "sample_12/models/broken.py").write_text("def broken(")
        self.assertEqual(inspect_project(self.root)["omitted_addons"], 1)
        report = self.invoke("review", self.root, "-v", 19, status=1)
        self.assertEqual(report["addons_checked"], 13)
        self.assertIn("python.syntax", [f["rule"] for f in report["findings"]])

    def test_audit_warnings_are_distinct_from_verified_defects(self):
        write_addon(self.addon)
        (self.addon / "models/extra.py").write_text(
            "def report(self, name):\n    self.sudo()\n    self.env.cr.execute(f'SELECT {name}')\n"
            "    self.env.cr.commit()\n")
        normal = self.invoke("review", self.addon, "-v", 19)
        self.assertEqual({f["rule"] for f in normal["findings"]},
                         {"security.sudo", "transaction.commit", "sql.dynamic"})
        self.assertEqual(normal["runtime_validation"], "not-run")
        self.assertFalse(self.invoke("review", self.addon, "-v", 19, "--strict", status=1)["ok"])

    def test_lab_plan_never_starts_containers(self):
        write_addon(self.addon)
        result = self.invoke("test", self.addon, "-v", 19)
        self.assertEqual(result["runtime_validation"], "not-run")
        self.assertNotIn("ok", result)
        self.assertIn("error", self.invoke("test", self.addon, "-v", 18, status=1))
        self.assertIn("error", self.invoke("test", self.addon, "-v", 19, "--dependency", self.addon, status=1))

    def test_lab_rejects_contradictory_success_summary(self):
        for event in ("FAIL: Demo.test_total", "ERROR: Demo.test_total", "CRITICAL: aborted",
                      "FAIL: setUpClass", "Odoo version 18.0"):
            with self.subTest(event=event):
                log = f"Odoo version 19.0\n{event}\n0 failed, 0 error(s) of 2 tests"
                self.assertFalse(lab.outcome(log, 0, "19.0")["ok"])
        log = "Odoo version 19.0\nOdoo version 19.0\n0 failed, 0 error(s) of 2 tests"
        self.assertTrue(lab.outcome(log, 0, "19.0")["ok"])

    def test_lab_rejects_empty_failures_unknown_output_or_wrong_series(self):
        good = "Odoo version 19.0\n0 failed, 0 error(s) of 1 tests"
        self.assertTrue(lab.outcome(good, 0, "19.0")["ok"])
        for log in ("", good.replace("19.0", "18.0"), good.replace("1 tests", "0 tests"),
                    good.replace("0 failed", "1 failed"), good + "\nERROR odoo"):
            self.assertFalse(lab.outcome(log, 0, "19.0")["ok"])
        self.assertFalse(lab.outcome(good, 1, "19.0")["ok"])
