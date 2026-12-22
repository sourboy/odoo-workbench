"""Operation contracts exercised without a personal source registry or Odoo server."""
import io
import json
import os
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from odoo_dev import api, cli, panel, project
from odoo_dev.cli import workbench
from odoo_dev.cli.desk_actions import perform
from odoo_dev.operations import engine
from odoo_dev.operations.context import project_at
from odoo_dev.operations.delivery import review_delivery
from odoo_dev.workbench_state import Store
from test_delivery import source


class OperationContracts(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        env = patch.dict(os.environ, HOME=str(self.root / "home"), NO_COLOR="1",
                         ODOO_WORKBENCH_ROLE="developer", ODOO_DEV_SOURCES=str(self.root / "empty.json"))
        env.start()
        self.addCleanup(env.stop)
        self.folder = self.root / "addons"
        self.folder.mkdir()
        self.addon = self.folder / "demo"
        engine.execute("scaffold", self.addon, "19")
        self.ctx = project_at(self.root)
        self.store = Store(self.root / "session")

    def command(self, *args, status=0):
        out = io.StringIO()
        with redirect_stdout(out):
            try:
                cli.main([*map(str, args), "--json"])
            except SystemExit as exc:
                self.assertEqual(exc.code, status)
            else:
                self.assertEqual(status, 0)
        return json.loads(out.getvalue())

    def test_registry_is_closed_and_local_actions_are_not_public_tools(self):
        self.assertNotIn("scaffold", api.OPERATIONS)
        self.assertNotIn("update", api.OPERATIONS)
        with self.assertRaises(TypeError):
            engine.CATALOG["other"] = engine.CATALOG["review"]
        with self.assertRaises(ValueError):
            engine.read("unknown")
        for name, spec in engine.CATALOG.items():
            if not spec.query:
                with self.subTest(name=name), self.assertRaises(PermissionError):
                    engine.read(name)

    def test_query_channel_rejects_every_effectful_option_before_execution(self):
        for name, spec in engine.CATALOG.items():
            args = ("19",) if name == "verify" else (self.folder, "19")
            for option in spec.local_only:
                with self.subTest(name=name, option=option), self.assertRaises(PermissionError):
                    engine.read(name, *args, **{option: True})

    def test_review_and_impact_match_across_channels(self):
        self.assertEqual(self.ctx.addons, self.folder)
        report = engine.read("review", self.folder, "19")
        self.assertEqual(self.command("review", self.folder, "-v", 19), report)
        self.assertEqual(json.loads(api.review_project(str(self.folder), "19")), report)
        self.assertEqual(engine.read("overview", self.folder, "19")["review"], report)
        metrics = {}
        perform("4", self.ctx, self.store, "2", metrics=metrics)
        self.assertEqual(metrics, {"errores": report["errors"], "avisos": report["warnings"]})
        old = self.root / "old"
        old.mkdir()
        engine.execute("scaffold", old / "demo", "19")
        (self.addon / "models/item.py").write_text("# updated")
        expected = engine.read("impact", self.folder, "19", before=old)
        self.assertEqual(json.loads(api.get_change_impact(str(self.folder), str(old), "19")), expected)
        self.assertEqual(review_delivery(self.ctx, self.store, str(old), impact_only=True).data, expected)

    def test_panel_runs_security_once_and_reports_the_same_counts(self):
        with patch.object(project, "security_review", wraps=project.security_review) as check:
            data = panel.collect_panel_data(self.folder, "19")
        check.assert_called_once()
        report = engine.read("security", self.folder, "19")
        self.assertEqual(report, self.command("security", self.folder, "-v", 19))
        self.assertEqual(data["security_and_style"]["security_errors"], report["errors"])
        self.assertEqual(data["delivery"]["release_status"], "blocked")

    def test_assessment_same_sources_same_evidence(self):
        core = self.root / "core"
        source(core, 19)
        self.store.put("source:19.0", str(core))
        result = review_delivery(self.ctx, self.store)
        public = json.loads(api.review_odoo_change(str(self.folder), "19", source=str(core), include_analysis=True))
        terminal = self.command("analyze", self.folder, "-v", 19, "--source", core, status=int(not public["ok"]))
        for key in ("risk", "candidate", "release_status", "runtime_validation", "errors"):
            self.assertEqual(result.data[key], public[key])
            self.assertEqual(result.data[key], terminal[key])
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.metrics["revision"], public["candidate"][:16])

    def test_classic_and_textual_status_agree(self):
        output = io.StringIO()
        with redirect_stdout(output):
            workbench.action("7", "1", self.ctx, None)
        self.assertEqual(output.getvalue().strip(), perform("7", self.ctx, self.store, "1"))

    def test_write_denied_but_preview_allowed_for_reader(self):
        target = self.folder / "another"
        with patch.dict(os.environ, ODOO_WORKBENCH_ROLE="reader"):
            self.assertTrue(engine.execute("scaffold", target, "19", dry_run=True)["files"])
            with self.assertRaises(PermissionError):
                engine.execute("scaffold", target, "19")
            with self.assertRaises(PermissionError):
                engine.execute("update", apply=True)
        self.assertFalse(target.exists())

    def test_strict_mode_is_local_to_one_request(self):
        (self.addon / "tests/__init__.py").write_text("")
        strict = engine.read("review", self.folder, "19", strict=True)
        normal = engine.read("review", self.folder, "19")
        self.assertTrue(normal["warnings"])
        self.assertTrue(normal["ok"])
        self.assertFalse(strict["ok"])
