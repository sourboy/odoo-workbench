"""Tests for 1.2.0 project profiles, install/update flows, guidance aliases, and native bundle plan."""
from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from odoo_dev import cli, guidance, project_profile, skill_install

ROOT = Path(__file__).resolve().parents[1]


def _load_build_native():
    spec = importlib.util.spec_from_file_location("build_native", ROOT / "scripts/build_native.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Release120Tests(unittest.TestCase):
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

    def test_project_profile_init_inheritance_override_and_boundaries(self):
        project = self.root / "tienda"
        nested = project / "addons" / "mi_modulo"
        nested.mkdir(parents=True)
        (project / ".git").mkdir()

        preview_out, _ = self.invoke("init", project, "-v", "19", "--workflow", "bigdata", "--dry-run", "--json")
        preview = json.loads(preview_out)
        self.assertEqual(preview["status"], "would_create")
        self.assertFalse((project / project_profile.PROFILE).exists())

        created_out, _ = self.invoke("init", project, "-v", "19", "--workflow", "bigdata", "--json")
        created = json.loads(created_out)
        self.assertEqual(created["status"], "created")
        self.assertEqual(created["series"], "19.0")
        self.assertEqual(created["workflow"], "bigdata")
        self.assertTrue((project / project_profile.PROFILE).is_file())

        same_out, _ = self.invoke("init", project, "-v", "19", "--workflow", "bigdata", "--json")
        self.assertEqual(json.loads(same_out)["status"], "current")

        # Conflicting init refuses to overwrite existing profile.
        conflict_out, _ = self.invoke("init", project, "-v", "18", "--json", status=1)
        self.assertIn("error", json.loads(conflict_out))
        conflict_compact, _ = self.invoke("init", project, "-v", "18", "--format", "compact", status=1)
        self.assertFalse(json.loads(conflict_compact)["ok"])

        # Nested directory inherits series and workflow automatically.
        original = Path.cwd()
        self.addCleanup(os.chdir, original)
        os.chdir(nested)

        inherited_out, _ = self.invoke("plan", "Reporte contable", "--format", "compact")
        inherited = json.loads(inherited_out)
        self.assertEqual(inherited["series"], "19.0")
        self.assertEqual(inherited["workflow"], "bigdata")

        # Explicit -v overrides series and does not inherit the 19.0 workflow.
        override_out, _ = self.invoke("plan", "Reporte contable", "-v", "18", "--format", "compact")
        override = json.loads(override_out)
        self.assertEqual(override["series"], "18.0")
        self.assertNotEqual(override["workflow"], "bigdata")

        # --no-project ignores .odoo-dev-project.json completely.
        ignored_out, _ = self.invoke("plan", "Reporte contable", "--no-project", "--format", "compact")
        ignored = json.loads(ignored_out)
        self.assertNotIn("series", ignored)
        self.assertIn("confirm_series", ignored["stop_reasons"])

        # Delivery gate must never silently inherit series from .odoo-dev-project.json.
        gate_out, _ = self.invoke("gate", nested, "--json", status=2)
        self.assertFalse(json.loads(gate_out)["ok"])

    def test_project_profile_rejects_symlink_and_invalid_json(self):
        project = self.root / "bad_project"
        project.mkdir()
        target = self.root / "outside.json"
        target.write_text('{"schema": 1, "series": "19.0", "workflow": "auto", "steps": []}\n', encoding="utf-8")
        (project / project_profile.PROFILE).symlink_to(target)
        with self.assertRaises(ValueError):
            project_profile.load_profile(project)

        (project / project_profile.PROFILE).unlink()
        (project / project_profile.PROFILE).write_text('{"schema": 99}', encoding="utf-8")
        with self.assertRaises(ValueError):
            project_profile.load_profile(project)

    @patch.dict(os.environ, ODOO_WORKBENCH_ROLE="maintainer")
    def test_install_detected_and_update_workflow(self):
        # Create fake client folder in isolated HOME.
        (self.root / ".kiro").mkdir()
        with patch("shutil.which", return_value=None):
            overview_out, _ = self.invoke("install", "--no-input", "--json")
            overview = json.loads(overview_out)
            self.assertEqual(overview["status"], "cli_ready")
            self.assertEqual(overview["detected"], ["kiro"])

            # Mutually exclusive flags rejected.
            self.invoke("install", "--detected", "--agent", "kiro", "--json", status=1)

            # Preview does not write.
            preview_out, _ = self.invoke("install", "--detected", "--dry-run", "--json")
            preview = json.loads(preview_out)
            self.assertEqual(preview["status"], "preview")
            target = self.root / ".kiro/skills/odoo-dev/SKILL.md"
            self.assertFalse(target.exists())

            # --detected --yes applies installation.
            applied_out, _ = self.invoke("install", "--detected", "--yes", "--json")
            applied = json.loads(applied_out)
            self.assertEqual(applied["status"], "applied")
            self.assertTrue(target.is_file())

            # Simulate outdated managed copy; update previews first, then applies.
            target.write_bytes(skill_install._managed(b"outdated"))
            upd_preview_out, _ = self.invoke("update", "--json")
            upd_preview = json.loads(upd_preview_out)
            self.assertEqual(upd_preview["status"], "preview")
            self.assertEqual(upd_preview["results"][0]["status"], "would_update")
            self.assertEqual(target.read_bytes(), skill_install._managed(b"outdated"))

            upd_apply_out, _ = self.invoke("update", "--apply", "--json")
            upd_apply = json.loads(upd_apply_out)
            self.assertEqual(upd_apply["status"], "applied")
            self.assertEqual(upd_apply["results"][0]["status"], "updated")
            self.assertTrue(target.read_bytes().startswith(skill_install.BUNDLED.read_bytes()))

            # User-edited copy must not be overwritten by update --apply.
            target.write_text("custom edits", encoding="utf-8")
            conflict_out, _ = self.invoke("update", "--apply", "--json", status=1)
            conflict = json.loads(conflict_out)
            self.assertFalse(conflict["ok"])
            self.assertEqual(target.read_text(encoding="utf-8"), "custom edits")

    def test_guidance_compatibility_aliases(self):
        for feature, v1, v2, expected_1, expected_2 in (
            ("res.groups", "18", "19", "res.groups.category_id", "res.groups.privilege + privilege_id"),
            ("category_id", "18", "19", "res.groups.category_id", "res.groups.privilege + privilege_id"),
            ("oe_chatter", "17", "18", "oe_chatter with mail fields", "<chatter/>"),
            ("card", "17", "18", "kanban-box", "card"),
            ("_compute_display_name", "16", "18", "available", "removed; customize _compute_display_name"),
            ("models.Constraint", "18", "19", "_sql_constraints", "models.Constraint"),
            ("odoo.osv.expression", "18", "19", "domain lists and odoo.osv.expression",
             "odoo.fields.Domain; odoo.osv deprecated"),
        ):
            with self.subTest(feature=feature):
                res = guidance.compatibility(feature, [v1, v2])
                self.assertEqual(res["status"], "documented")
                self.assertEqual(res["versions"][f"{v1}.0"], expected_1)
                self.assertEqual(res["versions"][f"{v2}.0"], expected_2)
                self.assertTrue(res["sources"])

    def test_build_native_script_plan_and_assets(self):
        if not (ROOT / "scripts/build_native.py").is_file():
            self.skipTest("Source checkout required for native build script check")
        builder = _load_build_native()
        report = builder.build(self.root / "native_out", check_only=True)
        self.assertTrue(report["ok"])
        self.assertEqual(report["asset_count"], len(builder.BUNDLED_DATA))
        cmd = report["command"]
        self.assertIn("--collect-submodules", cmd)
        self.assertIn("odoo_dev", cmd)
        self.assertIn("--copy-metadata", cmd)
        self.assertIn("odoo-dev-toolkit", cmd)
        self.assertIn("mcp", cmd)
        self.assertIn("docker", cmd)
        joined = " ".join(cmd)
        for required in ("skills", "manual-de-uso.md", "widget_catalog.json", "SKILL.md",
                         "checksums.py", "guard_files", "graphify_worker.py"):
            self.assertIn(required, joined)


if __name__ == "__main__":
    unittest.main()
