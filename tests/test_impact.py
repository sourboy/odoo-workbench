"""Change-impact contracts, including real local Git and an intentionally stale QWeb report."""
from contextlib import redirect_stdout
import inspect
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from impact_demo import example, write
from odoo_dev import api, cli, lab
from odoo_dev.impact import analyze_changes


class ImpactTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.old, self.new = self.root / "baseline", self.root / "working"
        example(self.old)
        example(self.new, "x_delivery_code")

    def invoke(self, *args, status=0):
        stream = io.StringIO()
        with redirect_stdout(stream):
            try:
                cli.main(["impact", str(self.new), "-v", "19", "--json", *map(str, args)])
            except SystemExit as exc:
                self.assertEqual(exc.code, status)
            else:
                self.assertEqual(status, 0)
        return json.loads(stream.getvalue())

    def test_stale_report_line_and_fix(self):
        result = self.invoke("--before", self.old, "--strict", status=1)
        self.assertEqual(list(result["changes"]), ["route_base"])
        self.assertEqual(result["test_addons"], ["route_base", "route_report"])
        ref, = result["references"]
        self.assertEqual((ref["symbol"], ref["file"], ref["line"]),
                         ("res.partner.x_route_code", "route_report/report.xml", 4))
        self.assertEqual(result["runtime_validation"], "not-run")
        self.assertEqual(result, json.loads(api.get_change_impact(str(self.new), str(self.old), "19", True)))
        example(self.new, "x_delivery_code", "x_delivery_code")
        fixed = self.invoke("--before", self.old, "--strict")
        self.assertTrue(fixed["ok"])
        self.assertEqual(fixed["references"], [])
        self.assertEqual(fixed["release_status"], "requires_project_validation")

    def test_graph_reverses_transitive_edges_and_separates_support(self):
        for root in (self.old, self.new):
            for name, depends in [("z_summary", ["route_report", "shared"]), ("shared", ["base"]),
                                  ("untouched", ["shared"])]:
                write(root / name, "__manifest__.py", repr({"depends": depends}))
        result = self.invoke("--before", self.old)
        self.assertEqual(result["impact_chains"]["z_summary"], ["route_base", "route_report", "z_summary"])
        self.assertEqual(result["support_addons"], ["shared"])
        self.assertNotIn("untouched", result["test_addons"])
        self.assertIn("z_summary", " ".join(result["warnings"]))

    def test_undeclared_use_and_its_dependents(self):
        for root in (self.old, self.new):
            write(root, "route_report/__manifest__.py", "{'depends': ['base']}")
            write(root, "analytics/__manifest__.py", "{'depends': ['route_report']}")
            write(root, "export/__manifest__.py", "{}")
            write(root, "export/query.sql", "SELECT p.x_route_code FROM res_partner p")
            write(root, "export/xlsx.py", "def line(o): return o.x_route_code")
        result = self.invoke("--before", self.old)
        self.assertEqual(result["impact_chains"]["analytics"], ["route_base", "route_report", "analytics"])
        self.assertEqual({row["file"] for row in result["references"]},
                         {"export/query.sql", "export/xlsx.py", "route_report/report.xml"})

    def test_signature_type_model_deleted_id_and_no_code_disclosure(self):
        for root in (self.old, self.new):
            write(root, "dashboard/__manifest__.py", "{}")
            write(root, "dashboard/use.xml", '<odoo><template id="dash" inherit_id="route_base.layout"/></odoo>')
            write(root, "dashboard/use.py", "def total(r): return r.route_amount() + r.x_fee")
            write(root, "dashboard/report.sql", "SELECT count(*) FROM route_detail")
        write(self.old, "route_base/layout.xml", '<odoo><template id="layout"/></odoo>')
        source = '''class Route:
    _name = "route.detail"
    x_fee = fields.Float()
    def route_amount(self, token="SECRET_DO_NOT_RETURN"): pass
'''
        write(self.old, "route_base/detail.py", source)
        write(self.new, "route_base/detail.py", source.replace("Float", "Char").replace("token=", "extra, token="))
        result = self.invoke("--before", self.old)
        self.assertNotIn("SECRET_DO_NOT_RETURN", json.dumps(result))
        self.assertEqual({r["kind"] for r in result["references"] if r["consumer"] == "dashboard"},
                         {"field", "model", "xmlid", "method"})
        self.assertIn("signature_or_type", {c["change"] for c in result["contracts"]})

    def test_method_body_change_selects_consumer_without_claiming_breakage(self):
        example(self.new)
        for root, amount in ((self.old, 10), (self.new, 30)):
            write(root, "route_base/value.py",
                  f'class Route:\n    _inherit = "res.partner"\n    def route_total(self): return {amount}')
            write(root, "route_report/__manifest__.py", "{}")
            write(root, "route_report/use.py", "def x(o): return o.route_total()")
        result = self.invoke("--before", self.old, "--strict")
        self.assertIn("route_report", result["test_addons"])
        self.assertEqual(result["references"][0]["change"], "definition")

    def test_removed_provider_blocks_execution(self):
        shutil.rmtree(self.new / "route_base")
        with patch.object(lab, "test_addon") as runner:
            result = self.invoke("--before", self.old, "--run", status=1)
            runner.assert_not_called()
        self.assertEqual(result["changes"]["route_base"]["status"], "removed")
        self.assertIn("route_report", result["errors"][0])

    def test_no_changes_and_no_false_green_lab(self):
        example(self.new)
        normal = self.invoke("--before", self.old, "--strict")
        self.assertEqual(normal["test_addons"], [])
        self.assertEqual(normal["runtime_validation"], "not-run")
        self.assertFalse(self.invoke("--before", self.old, "--run", status=1)["ok"])

    def test_docker_opt_in_is_coinstalled_and_selective(self):
        with patch.object(lab, "test_addon", side_effect=[{"ok": True}, {"ok": False}]) as runner:
            self.invoke("--before", self.old)
            runner.assert_not_called()
            result = self.invoke("--before", self.old, "--run", status=1)
        self.assertEqual(result["runtime_validation"], "failed")
        self.assertEqual([c.kwargs["coinstall"] for c in runner.call_args_list], [["route_report"], ["route_base"]])
        self.assertIn("error", json.loads(api.get_change_impact(str(self.old), str(self.old), "19")))
        self.assertNotIn("run", inspect.signature(api.get_change_impact).parameters)
        error = lab.outcome("ERROR: TestRouteSheet.test_render_route\nSECRET", 1, "19.0")
        self.assertEqual(error["failed_tests"], ["TestRouteSheet.test_render_route"])
        self.assertNotIn("SECRET", json.dumps(error))

    def test_bad_version_duplicate_and_unsafe_sources(self):
        for filename, text in [("bad.xml", "<!DOCTYPE foo><odoo/>"), ("bad.py", "def x("),
                               ("mirror/route_base/__manifest__.py", "{}"),
                               ("wrong/__manifest__.py", "{'version':'18.0.1.0.0'}")]:
            path = self.new / (filename if "/" in filename else "route_base/" + filename)
            write(self.new, path.relative_to(self.new), text)
            self.assertIn("error", self.invoke("--before", self.old, status=1))
            path.unlink()
        (self.new / "route_base/linked.py").symlink_to(self.old / "route_base/partner.py")
        self.assertIn("error", self.invoke("--before", self.old, status=1))

    def test_supported_series_static_only(self):
        for major in range(15, 21):
            for root in (self.old, self.new):
                for path in root.glob("*/__manifest__.py"):
                    write(path.parent, path.name, repr({"version": f"{major}.0.1.0.0"}))
            result = analyze_changes(self.new, self.old, str(major))
            self.assertEqual(result["series"], f"{major}.0")
            self.assertEqual(result["runtime_validation"], "not-run")
            self.assertIn("route_report", result["test_addons"])

    def test_git_subdirectory_commit_staged_untracked_and_deletions(self):
        repo = self.root / "repo with spaces"
        self.new = repo / "addons"
        shutil.copytree(self.old, self.new)
        write(self.new, "route_base/obsolete.sql", "SELECT 1")
        def git(*args):
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            return subprocess.run(["git", "-c", "user.name=Example", "-c", "user.email=test@example.invalid",
                                   "-c", "commit.gpgsign=false", "-c", "core.hooksPath=" + os.devnull, *args],
                                  cwd=repo, env=env, capture_output=True, check=True, text=True).stdout.strip()
        git("init")
        git("add", ".")
        git("commit", "-m", "baseline")
        sha = git("rev-parse", "HEAD")
        self.assertEqual(self.invoke()["changes"], {})
        example(self.new, "x_delivery_code")
        git("add", "addons/route_base/partner.py")
        (self.new / "route_base/obsolete.sql").unlink()
        write(self.new, "extra/__manifest__.py", "{}")
        write(self.new, "extra/new file.sql", "SELECT 2")
        index = git("status", "--porcelain")
        result = self.invoke()
        self.assertEqual(git("status", "--porcelain"), index)
        self.assertEqual(result["base_commit"], sha)
        self.assertEqual(result["changes"]["extra"]["status"], "added")
        self.assertIn("route_base/obsolete.sql", result["changes"]["route_base"]["files"])
        self.assertIn("route_report", result["test_addons"])
        git("add", ".")
        git("commit", "-m", "change")
        self.assertEqual(self.invoke()["changes"], {})
        self.assertEqual(self.invoke("--base", "HEAD~1"), result)
        self.assertIn("error", self.invoke("--base", "unknown-branch", status=1))
        self.assertIn("error", self.invoke("--base=--help", status=1))

    def test_skill_discovery(self):
        path = "business/odoo_module_interaction"
        for request in ["verificación de cambios", "regresión entre módulos", "impact analysis"]:
            self.assertIn(path, api.find_skill_for_task(request, "19"))
        self.assertIn("odoo-dev impact", api.read_skill_reference(path, "change-impact.md", "19"))
        self.assertIn("change-impact.md", api.get_debugging_plan("Otro reporte falló tras un cambio", "19"))

    def test_readable_summary_distinguishes_risk_from_executed_failures(self):
        stream = io.StringIO()
        with redirect_stdout(stream):
            cli.main(["impact", str(self.new), "-v", "19", "--before", str(self.old)])
        self.assertIn("route_base → route_report", stream.getvalue())
        self.assertIn("report.xml:4", stream.getvalue())
        self.assertIn("sin ejecutar", stream.getvalue())
