"""Regression tests for Odoo Workbench v1.5.0 improvements."""
from __future__ import annotations

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from odoo_dev import impact, lab, project, probe, ux
from odoo_dev.cli.desk import Desk
from odoo_dev.cli.desk_actions import perform
from odoo_dev.guidance import version_profile
from odoo_dev.operations import engine
from odoo_dev.workbench_state import Store, incremental


class Release150CoreTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        env = patch.dict(
            os.environ,
            HOME=str(self.root / "home"),
            NO_COLOR="1",
            ODOO_WORKBENCH_ROLE="developer",
            ODOO_DEV_SOURCES=str(self.root / "empty.json"),
        )
        env.start()
        self.addCleanup(env.stop)

    def test_lab_outcome_extracts_odoo_parse_and_field_errors(self):
        sample_log = (
            "2026-12-21 19:39:00,100 1 INFO odoo_test odoo: Odoo version 19.0\n"
            "2026-12-21 19:39:02,200 1 ERROR odoo_test odoo.tools.convert: ParseError: while parsing views/item_views.xml:9\n"
            "odoo.exceptions.ValidationError: Field \"partner_missing_id\" does not exist in model \"delivery_demo.item\"\n"
        )
        res = lab.outcome(sample_log, 255, "19.0")
        self.assertFalse(res["ok"])
        self.assertTrue(res["error_summary"])
        joined = " ".join(res["error_summary"])
        self.assertIn("ParseError", joined)
        self.assertIn("partner_missing_id", joined)

    def test_review_and_incremental_detect_unknown_xml_field_on_local_model(self):
        addons = self.root / "addons"
        addons.mkdir()
        addon = addons / "delivery_demo"
        engine.execute("scaffold", addon, "19")
        # Clean scaffold must pass with 0 errors
        clean = project.review_project(addons, "19")
        self.assertTrue(clean["ok"], clean["findings"])

        # Break XML field reference on local model
        xml_path = addon / "views/item_views.xml"
        xml_path.write_text(
            xml_path.read_text(encoding="utf-8").replace('name="partner_id"', 'name="partner_missing_id"', 1),
            encoding="utf-8",
        )
        broken = project.review_project(addons, "19")
        self.assertFalse(broken["ok"])
        matches = [f for f in broken["findings"] if f["rule"] == "xml.unknown_field"]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["line"], 9)
        self.assertIn("partner_missing_id", matches[0]["message"])

        # Incremental review must also report the error (not 0 errors)
        store = Store(self.root / "prefs")
        inc = incremental(addons, "19.0", store)
        self.assertGreaterEqual(inc["errors"], 1)

    def test_impact_ignores_unrelated_independent_addon_views(self):
        before = self.root / "before"
        after = self.root / "after"
        before.mkdir()
        after.mkdir()
        engine.execute("scaffold", before / "delivery_demo", "19")
        engine.execute("scaffold", after / "delivery_demo", "19")
        # Independent second addon with its own model that also happens to have partner_id
        engine.execute("scaffold", after / "ventas_junior", "19")

        model_py = after / "delivery_demo/models/item.py"
        model_py.write_text(
            model_py.read_text(encoding="utf-8").replace("partner_id = fields.Many2one", "customer_id = fields.Many2one", 1),
            encoding="utf-8",
        )
        result = impact.analyze_changes(after, before, "19")
        ref_files = {r["file"] for r in result["references"]}
        self.assertIn("delivery_demo/views/item_views.xml", ref_files)
        self.assertNotIn("ventas_junior/views/item_views.xml", ref_files)

    def test_ux_routes_discount_request_to_sales(self):
        plan = ux.experience_plan("quiero agregar descuentos a clientes", "read", version_profile("19"))
        self.assertEqual(plan["menu"], "Ventas → Operaciones existentes")

    def test_probe_json2_auth_error_explains_api_key_and_xmlrpc(self):
        with patch.object(probe, "_http_json", return_value=(401, {"message": "Unauthorized"})), \
                patch.dict(os.environ, WB_BAD_KEY="dummy"):
            with self.assertRaises(PermissionError) as ctx:
                probe._call_readonly(
                    {
                        "url": "http://127.0.0.1:8069", "scheme": "http", "host": "127.0.0.1", "port": 8069,
                        "database": "demo", "protocol": "json2", "token_env": "WB_BAD_KEY", "login": "",
                    },
                    "res.partner", "search_read", args=[], kwargs={"limit": 1}, timeout=5,
                )
        self.assertIn("API Key", str(ctx.exception))
        self.assertIn("--protocol xmlrpc", str(ctx.exception))

    def test_test_run_operation_enforces_reader_permissions(self):
        addons = self.root / "addons"
        addons.mkdir()
        addon = addons / "demo_lab"
        engine.execute("scaffold", addon, "19")
        with self.assertRaises(PermissionError):
            engine.read("test-run", addon, "19")
        with patch.dict(os.environ, ODOO_WORKBENCH_ROLE="reader"):
            preview = engine.execute("test-run", addon, "19", run=False)
            self.assertEqual(preview["runtime_validation"], "not-run")
            with self.assertRaises(PermissionError):
                engine.execute("test-run", addon, "19", run=True)


class Release150DeskTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.store = Store(self.root / "prefs")
        self.folder = self.root / "addons"
        self.folder.mkdir()
        self.project = self.root, self.folder, "19.0"
        self.env = patch.dict(
            os.environ,
            ODOO_WORKBENCH_ROLE="developer",
            HOME=str(self.root / "home"),
            ODOO_DEV_SOURCES=str(self.root / "empty.json"),
        )
        self.env.start()
        self.addCleanup(self.env.stop)
        engine.execute("scaffold", self.folder / "demo_app", "19")

    async def choose(self, pilot, key: str) -> str:
        await pilot.press(*key, "enter")
        await pilot.app.workers.wait_for_complete()
        await pilot.pause()
        return str(pilot.app.query_one("#output").render())

    async def test_business_profile_menu_is_decluttered(self):
        app = Desk(self.store, self.root)
        async with app.run_test(size=(100, 30)) as pilot:
            await self.choose(pilot, "1")
            self.assertEqual(len(app.items), 6)
            for hidden in ("14", "17", "19", "20", "21", "24", "25"):
                self.assertNotIn(hidden, app.all_actions)
            self.assertIn("1", app.all_actions)
            self.assertIn("6", app.all_actions)
            self.assertIn("7", app.all_actions)
            self.assertIn("16", app.all_actions)

    async def test_developer_can_preview_cancel_and_see_five_state_test_status(self):
        app = Desk(self.store, self.root)
        async with app.run_test(size=(110, 34)) as pilot:
            await self.choose(pilot, "2")
            self.assertIn("24", app.all_actions)
            await self.choose(pilot, "4")
            preview = await self.choose(pilot, "2")
            self.assertIn("odoo:19.0", preview)
            self.assertIn("install → upgrade", preview)
            # Cancel safely
            await self.choose(pilot, "0")
            # Simulate recorded passed run and verify stage 4 -> 1 shows Superadas en Odoo 19.0
            self.store.put(
                f"lab-tests:19.0:{self.root}",
                {"demo_app": {"series": "19.0", "runtime_validation": "passed", "tests": 3, "ok": True}},
            )
            await self.choose(pilot, "4")
            status_text = await self.choose(pilot, "1")
            self.assertIn("Superadas en Odoo 19.0 (3 pruebas)", status_text)
