"""Project separation, read-only AI review and delivery blockers."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from impact_demo import example
from test_delivery import source, write
from odoo_dev import api, cli
from odoo_dev.sources import list_sources


def addon(root, name, version="18.0", depends=("base",)):
    write(root / name, "__manifest__.py", repr(dict(name=name, version=version, depends=list(depends))))
    write(root / name, "__init__.py", "raise RuntimeError('never import')")


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.home = self.root / "mis proyectos"
        for v in (17, 18, 19):
            checkout = self.root / "odoo" / str(v)
            source(checkout, v)
            write(checkout, "requirements.txt", "")
            write(checkout, "odoo/__main__.py", "raise RuntimeError('never run')")
            addons = checkout / ("odoo/addons" if v == 19 else "addons")
            addon(addons, "web", "1.0")
            if v == 19:
                addon(addons, "web_enterprise", "1.0")
            write(checkout, "odoo/addons/test_data_module/__manifest__.py", "{}")
        env = patch.dict(os.environ, {"ODOO_DEV_SOURCES": str(self.root / "registry.json")})
        env.start()
        self.addCleanup(env.stop)
        list_sources(self.root / "odoo", register=True)

    def invoke(self, *args, status=0):
        stream = io.StringIO()
        with redirect_stdout(stream):
            try:
                cli.main([*map(str, args), "--json"])
            except SystemExit as exc:
                self.assertEqual(exc.code, status, stream.getvalue())
            else:
                self.assertEqual(status, 0, stream.getvalue())
        return json.loads(stream.getvalue())

    def init(self, *args, name="tienda", version=18, status=0):
        return self.invoke("workspace", "init", name, "-v", version, "--home", self.home, *args, status=status)

    def test_preview_is_read_only_and_projects_are_separate(self):
        preview = self.init("--preview")
        self.assertFalse(self.home.exists())
        first = self.init()
        self.assertEqual(first["settings"], preview["settings"])
        root = Path(first["root"])
        conf = root / "config/local.conf"
        original = conf.read_text()
        self.assertIn("dbfilter = ^tienda_18_dev$", original)
        self.assertIn("http_interface = 127.0.0.1", original)
        self.assertNotIn("addons/custom", original)
        self.assertEqual(conf.stat().st_mode & 0o077, 0)
        self.assertTrue(all(line.startswith("#") for line in (root / "config/production.conf.example").read_text().splitlines()))
        self.assertNotIn("admin_passwd", json.dumps(first))
        self.assertIn("Ya existe", self.init(status=1)["error"])
        self.assertEqual(conf.read_text(), original)
        self.init("--port", 18069, name="otro", status=1)
        self.assertEqual(self.init(name="otro")["settings"]["port"], 18070)
        self.assertEqual(self.init(version=19)["edition"], "enterprise-integrado")
        self.assertEqual(len(self.invoke("workspace", "list", "--home", self.home)["projects"]), 3)
        self.assertIn("setuptools<82", (Path(self.init(version=17)["root"]) / "README.md").read_text())

    def test_bad_inputs_do_not_create_projects(self):
        for args in (("--port", 80), ("--pg-host", "prod.example.com"), ("--source", self.root / "odoo/19"),
                     ("--pg-host", "/tmp/x\nadmin_passwd = bad"), ("--oca", self.root / "missing")):
            self.init(*args, status=1)
        self.init(name="../bad", status=1)
        self.init("--community-only", version=19, status=1)
        self.init("--enterprise", self.root, version=19, status=1)
        self.init(version=20, status=1)
        self.assertFalse(self.home.exists())

    def test_repo_series_duplicates_and_refresh(self):
        ee = self.root / "enterprise"
        addon(ee, "web_enterprise", "1.0")
        oca = self.root / "reporting-engine"
        addon(oca, "report_xlsx", "17.0.1.1")
        self.init("--oca", oca, status=1)
        addon(oca, "report_xlsx")
        write(oca, ".git/HEAD", "ref: refs/heads/19.0")
        self.init("--oca", oca, status=1)
        write(oca, ".git/HEAD", "ref: refs/heads/18.0")
        created = self.init("--enterprise", ee, "--oca", oca)
        root = Path(created["root"])
        self.assertEqual(created["addons_path"][0], str(ee))
        self.assertIn("sin serie", created["warnings"][0])
        conf = root / "config/local.conf"
        before = conf.read_text()
        addon(root / "addons/custom", "propio", depends=["report_xlsx"])
        self.invoke("workspace", "check", root, status=1)
        self.invoke("workspace", "refresh", root)
        self.assertEqual(before.splitlines()[1], conf.read_text().splitlines()[1])
        self.assertIn("addons/custom", conf.read_text())
        state = json.loads(api.check_odoo_workspace(str(root)))
        self.assertNotIn("admin_passwd", str(state))
        report = self.invoke("preflight", root)
        self.assertFalse(report["source_problems"])
        self.assertEqual(report["scope"], str(root / "addons/custom"))
        self.assertEqual(report["release_status"], "blocked")
        self.assertIn("source_review", report["required_evidence"])
        self.invoke("preflight", root, "-v", 19, status=1)
        addon(root / "addons/oca/duplicate", "report_xlsx")
        self.assertIn("duplicado", self.invoke("workspace", "refresh", root, status=1)["error"])

    def test_refuse_edited_configuration_symlinks_and_implicit_addons(self):
        root = Path(self.init()["root"])
        file = root / "config/local.conf"
        orig = file.read_text()
        modified = orig + "db_host = prod\n"
        file.write_text(modified)
        self.invoke("workspace", "refresh", root, status=1)
        self.assertEqual(file.read_text(), modified)
        file.write_text(orig)
        addon(root / "data/addons/18.0", "hidden")
        self.invoke("workspace", "check", root, status=1)
        second = Path(self.init(name="dos")["root"])
        (second / "config").rename(second / "otra")
        (second / "config").symlink_to(root / "config")
        self.invoke("workspace", "refresh", second, status=1)
        self.assertEqual(file.read_text(), orig)

    def test_wizard_and_installer_can_cancel_or_create(self):
        stream = io.StringIO()
        with patch("sys.stdin.isatty", return_value=True), redirect_stdout(stream):
            with patch("builtins.input", side_effect=["19", "demo", str(self.home), "", "", "n"]):
                cli.main(["workspace"])
            self.assertFalse(self.home.exists())
            with patch("builtins.input", side_effect=["", "", "", "n", "", "s", "18", "demo", str(self.home), "", "", "", "s"]):
                cli.main(["setup"])
        self.assertIn("Vista previa", stream.getvalue())
        self.assertTrue((self.home / "demo-18.0/config/local.conf").exists())
        self.assertIn("Tu primer proyecto", self.invoke("workspace", "guide"))

    def test_invented_method_blocks_cli_mcp_and_gate(self):
        custom = self.root / "modules"
        addon(custom, "demo")
        write(custom, "demo/__init__.py", "from . import models")
        write(custom, "demo/models.py", "class Partner(models.Model):\n    _inherit = 'res.partner'\n    def create_order(self): return self.fake_api()")
        report = self.invoke("preflight", custom, "-v", 18, status=1)
        self.assertEqual(report, json.loads(api.review_odoo_change(str(custom), "18")))
        self.assertEqual(report["unresolved"][0]["name"], "fake_api")
        self.assertEqual(report["unresolved"][0]["use_line"], 3)
        self.assertEqual(report["runtime_validation"], "not-run")
        self.assertTrue({"restore", "change_scope", "permissions", "review"} <= set(report["required_evidence"]))
        self.assertEqual(report["release_status"], "blocked")
        blocked = self.invoke("gate", custom, "-v", 18, status=1)
        self.assertEqual(blocked["unresolved"], 1)
        self.assertEqual(blocked["request"]["checks"], report["required_evidence"])
        self.assertEqual(json.loads(api.review_odoo_change(str(custom), "20"))["release_status"], "blocked")

    def test_preflight_surfaces_cross_module_breakage_and_destructive_code(self):
        before, after = self.root / "before", self.root / "after"
        example(before)
        example(after, "x_new_code")
        write(after, "route_base/cleanup.sql", "ALTER TABLE route DROP COLUMN amount")
        report = self.invoke("preflight", after, "-v", 19, "--before", before, status=1)
        self.assertEqual(report["risk"], "critical")
        self.assertEqual(report["references"][0]["consumer"], "route_report")
        self.assertTrue({"risk_approval", "regression", "restore"} <= set(report["required_evidence"]))
        self.assertIn("route_report", report["test_addons"])
        self.assertIn("database", report["steps"])
        self.assertNotIn("change_scope", report["required_evidence"])

    @unittest.skipUnless(shutil.which("git"), "Git not installed")
    def test_preflight_actual_git_base(self):
        tree = self.root / "repo"
        example(tree)
        def git(*args):
            subprocess.run(["git", *args], cwd=tree, check=True, capture_output=True)
        git("init")
        git("add", ".")
        git("-c", "user.email=test@example.invalid", "-c", "user.name=Test", "commit", "-m", "initial")
        example(tree, "x_new_code")
        result = self.invoke("preflight", tree, "-v", 19, "--base", "HEAD", status=1)
        self.assertEqual(result["references"][0]["consumer"], "route_report")
        self.assertTrue(result["base_commit"])
        self.assertEqual(result["release_status"], "blocked")

    def test_catalog_routing(self):
        self.assertIn("odoo_workspace", api.find_skill_for_task("organizar el entorno de desarrollo", "18"))
        self.assertIn("odoo_review_audit", api.find_skill_for_task("revisar cambios antes de pasar a prod", "19"))
        self.assertIn("preflight", api.read_skill_reference("core/odoo_review_audit", "revision-de-cambios.md", "18"))
