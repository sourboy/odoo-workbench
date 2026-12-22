import os
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from odoo_dev.cli.desk import Desk, LOGO_LINES
from odoo_dev.cli.desk_actions import perform, update_info
from odoo_dev.workbench_state import Store, incremental


class DeskTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.store = Store(self.root / "prefs")
        self.folder = self.root / "addons"
        self.folder.mkdir()
        self.project = self.root, self.folder, "19.0"
        self.identity = patch.dict(os.environ, ODOO_WORKBENCH_ROLE="developer", HOME=str(self.root / "home"), ODOO_DEV_SOURCES=str(self.root / "sources.json"))
        self.identity.start()
        self.addCleanup(self.identity.stop)
        perform("2", self.project, self.store, "2", "demo", confirmed=True)

    async def choose(self, pilot, key):
        await pilot.press(*key, "enter")
        await pilot.app.workers.wait_for_complete()
        await pilot.pause()
        return str(pilot.app.query_one("#output").render())

    async def test_business(self):
        app = Desk(self.store, self.root)
        async with app.run_test(size=(75, 24)) as pilot:
            await self.choose(pilot, "1")
            # Business profile sees 5 direct actions + Salir (no nested submenus)
            self.assertEqual(len(app.items), 6)
            self.assertNotIn("14", app.all_actions)
            self.assertIn("Entrega pendiente", await self.choose(pilot, "3"))
            self.assertIn("Pruebas detectadas", await self.choose(pilot, "/pruebas"))
            self.assertIn("riesgo estático", await self.choose(pilot, "/historial"))
            await pilot.press("ctrl+t")
            self.assertEqual(app.theme, self.store.get("theme"))
            await self.choose(pilot, "5")
            self.assertIn("Ventas", await self.choose(pilot, "ventas"))
        restored = Desk(self.store, self.root / "prefs")
        async with restored.run_test() as pilot:
            self.assertEqual(restored.level, "1")
            self.assertIsNone(restored.project)
            await pilot.press("ctrl+p")
            key = next(k for k, p in restored.paths.items() if p == self.root)
            await self.choose(pilot, key)
            self.assertEqual(restored.project, self.project)

    async def test_junior(self):
        app = Desk(self.store, self.root)
        async with app.run_test(size=(113, 36)) as pilot:
            await self.choose(pilot, "2")
            # Tech profiles see 6 consolidated workflow stages + Salir
            self.assertEqual(len(app.items), 7)
            await self.choose(pilot, "2")
            await self.choose(pilot, "1")
            await self.choose(pilot, "cancelado")
            await self.choose(pilot, "0")
            self.assertFalse((self.folder / "cancelado").exists())
            await self.choose(pilot, "2")
            await self.choose(pilot, "1")
            await self.choose(pilot, "nuevo")
            created = await self.choose(pilot, "1")
            self.assertIn("Módulo creado", created)
            self.assertIn("Siguiente paso sugerido", created)
            self.assertTrue((self.folder / "nuevo/__manifest__.py").exists())
            # Process chaining: pressing "n" + Enter runs unified review (code + security + style)
            review_out = await self.choose(pilot, "n")
            self.assertIn("errores", review_out)
            self.assertIn("seguridad", review_out)

    async def test_intermediate(self):
        app = Desk(self.store, self.root)
        async with app.run_test(size=(95, 30)) as pilot:
            await self.choose(pilot, "3")
            await self.choose(pilot, "2")
            await self.choose(pilot, "2")
            await self.choose(pilot, "1")
            self.assertIn("Sitio web", await self.choose(pilot, "ventas"))
            await self.choose(pilot, "3")
            self.assertIn("Revisados: 1", await self.choose(pilot, "2"))
            await self.choose(pilot, "3")
            self.assertIn("Reutilizados: 1", await self.choose(pilot, "2"))
            self.assertNotIn("14", app.all_actions)

    async def test_senior(self):
        app = Desk(self.store, self.root)
        async with app.run_test(size=(118, 36)) as pilot:
            await self.choose(pilot, "4")
            await self.choose(pilot, "2")
            self.assertIn("relaciones", await self.choose(pilot, "3"))
            await self.choose(pilot, "5")
            await self.choose(pilot, "1")
            result = await self.choose(pilot, "")
            self.assertIn("Entrega bloqueada", result)
            # Missing sources automatically chains next step to source picker ("23")
            await self.choose(pilot, "n")
            self.assertEqual(app.field, "source")
            await pilot.press("escape")
            await pilot.press("ctrl+l")
            await self.choose(pilot, "1")
            self.assertEqual(app.level, "1")
            self.assertNotIn("14", app.all_actions)

    def test_permissions_and_extensions(self):
        with patch.dict(os.environ, ODOO_WORKBENCH_ROLE="reader"):
            with self.assertRaises(PermissionError):
                perform("2", self.project, self.store, "4", "forbidden", confirmed=True)
            with self.assertRaises(PermissionError):
                update_info(self.store, True)
        directory = self.store.home / "extensions"
        directory.mkdir()
        def pack(version, action):
            (directory / "sales.json").write_text(json.dumps(dict(version=version, action=action,
                                                        task="ventas", label="Ventas")))
        with patch.dict(os.environ, ODOO_WORKBENCH_ROLE="maintainer"), patch(
            "odoo_dev.operations.engine.sync_skills", return_value={"ok": True, "results": []}
        ):
            def apply_preview():
                metrics = {}
                update_info(self.store, metrics=metrics)
                update_info(self.store, True, preview=metrics["preview"])
            pack("2.0.0", "plan")
            apply_preview()
            pack("1.0.0", "search")
            apply_preview()
            pack("3.0.0", "shell")
            apply_preview()
            self.assertEqual(self.store.get("extensions")["sales"]["version"], "2.0.0")
            self.assertIn("Ventas", perform("ext:sales", self.project, self.store, "1"))

    def test_reverse_dependencies_and_removal(self):
        for name in ("consumer", "other"):
            perform("2", self.project, self.store, "2", name, confirmed=True)
        manifest = self.folder / "consumer/__manifest__.py"
        manifest.write_text(manifest.read_text().replace('["base",', '["demo", "base",'))
        incremental(self.folder, "19", self.store)
        (self.folder / "demo/change.py").write_text("# changed")
        self.assertEqual(incremental(self.folder, "19", self.store)["checked"], ["consumer", "demo"])
        (self.folder / "demo").rename(self.root / "removed")
        report = incremental(self.folder, "19", self.store)
        self.assertEqual(report["removed"], ["demo"])
        self.assertEqual(report["checked"], ["consumer"])

    async def test_arrows_and_panel_lifecycle(self):
        from http.client import HTTPConnection
        app = Desk(self.store, self.root)
        with patch("odoo_dev.cli.desk.webbrowser.open") as browser:
            async with app.run_test(size=(98, 30)) as pilot:
                await pilot.press("down", "enter")
                self.assertEqual(app.level, "2")
                await pilot.press("ctrl+l")
                await self.choose(pilot, "1")
                # Business profile: option 4 opens the executive panel directly
                await self.choose(pilot, "4")
                self.assertTrue(browser.call_args.args[0].endswith("/#resumen"))
                conn = HTTPConnection(*app.server.server_address, timeout=3)
                try:
                    conn.request("GET", "/")
                    response = conn.getresponse()
                    self.assertEqual(response.status, 200)
                    self.assertIn(b"Resumen ejecutivo", response.read())
                finally:
                    conn.close()
            self.assertIsNone(app.server)

    async def test_reader_changes_level_but_not_permission(self):
        with patch.dict(os.environ, ODOO_WORKBENCH_ROLE="reader"):
            app = Desk(self.store, self.root)
            async with app.run_test() as pilot:
                await self.choose(pilot, "4")
                self.assertNotIn("2", app.all_actions)
                await pilot.press("ctrl+l")
                await self.choose(pilot, "2")
                self.assertNotIn("2", app.all_actions)

    def test_optional_model_offline(self):
        with patch.dict(os.environ, ODOO_WORKBENCH_ASSISTANT="ollama"), patch(
            "odoo_dev.local_ai.ask_ollama", return_value={"ok": False}
        ):
            self.assertIn("Plan sin conexión", perform("16", self.project, self.store, "1", "ventas"))

    async def test_partial_confirmation_never_writes(self):
        app = Desk(self.store, self.root)
        async with app.run_test() as pilot:
            for key in ("2", "2", "1", "pedido", "cr"):
                await self.choose(pilot, key)
            self.assertFalse((self.folder / "pedido").exists())
            self.assertEqual(app.mode, "confirm")
            await self.choose(pilot, "")
            self.assertEqual(app.mode, "home")
            self.assertFalse((self.folder / "pedido").exists())

    def test_rules_change_invalidates_cached_checks(self):
        incremental(self.folder, "19", self.store)
        with patch("odoo_dev.workbench_state.rules_version", return_value="new"):
            self.assertEqual(incremental(self.folder, "19", self.store)["checked"], ["demo"])

    def test_preview_bound_to_recipe(self):
        d = self.store.home / "extensions"
        d.mkdir()
        with patch.dict(os.environ, ODOO_WORKBENCH_ROLE="maintainer"):
            metrics = {}
            update_info(self.store, metrics=metrics)
            (d/"new.json").write_text(json.dumps(dict(version="1.0.0", action="plan", task="ventas", label="Plan")))
            with self.assertRaises(ValueError):
                update_info(self.store, True, preview=metrics["preview"])
            self.assertFalse(self.store.get("extensions", {}))

    def test_no_false_test_evidence(self):
        from odoo_dev.panel import collect_panel_data
        tests = self.folder / "demo/tests"
        for init, body in [("", (tests/"test_security.py").read_text()),
                           ("from . import test_security", "class Example:\n    def test_fake(self): pass"),
                           ("from . import test_security", "syntax !")]:
            (tests / "__init__.py").write_text(init)
            (tests / "test_security.py").write_text(body)
            data = collect_panel_data(self.folder, "19")
            self.assertFalse(next(x for x in data["delivery"]["checklist"] if x["id"] == "tests_present")["ok"])
            self.assertEqual(data["tests_and_i18n"]["modules"][0]["discovery"], "pending")
            self.assertEqual(data["delivery"]["release_status"], "blocked")

    def test_reader_cannot_update_from_cli(self):
        from odoo_dev import cli, skill_install
        from contextlib import redirect_stdout, redirect_stderr
        from io import StringIO
        dest = self.root / "home" / ".agents/skills/odoo-dev/SKILL.md"
        dest.parent.mkdir(parents=True)
        orig = skill_install._managed(b"old")
        dest.write_bytes(orig)
        with patch.dict(os.environ, ODOO_WORKBENCH_ROLE="reader"), redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            for argv in (["update","--apply"], ["install","--skills","--agent","codex","--update"]):
                with self.assertRaises(SystemExit) as caught:
                    cli.main(argv + ["--json"])
                self.assertNotEqual(caught.exception.code, 0)
                self.assertEqual(dest.read_bytes(), orig)

    def test_logo_has_four_lines_with_octopus_and_proper_d_ascender(self):
        rendered = "".join(text for text, _ in LOGO_LINES).splitlines()
        self.assertEqual(len(rendered), 4)
        self.assertEqual(rendered[0], "   ▄███▄                 ██")
        self.assertTrue(rendered[1].startswith("   █◕█◕█     "))
        self.assertTrue(rendered[2].startswith("  ▄█████▄    "))
        self.assertTrue(rendered[3].startswith(" ▄▀  █  ▀▄   "))

    async def test_progressive_stage_navigation_and_live_search(self):
        app = Desk(self.store, self.root)
        async with app.run_test(size=(100, 32)) as pilot:
            await self.choose(pilot, "3")
            # 6 clean stages + Salir, every stage has at most 3 distinct use cases
            self.assertEqual(len(app.items), 7)
            for _, _, keys in app.stage_map.values():
                self.assertLessEqual(len(keys), 3)
            # Live search across all stages with leading '/'
            await self.choose(pilot, "/exportar")
            self.assertEqual(app.mode, "export_profile")
            await pilot.press("escape")
            self.assertEqual(app.mode, "home")
            # Switch to business profile via Ctrl+L: 5 direct actions, zero nested clutter
            await pilot.press("ctrl+l")
            await self.choose(pilot, "1")
            self.assertEqual(len(app.items), 6)
            self.assertNotIn("23", app.all_actions)
            self.assertIn("Entrega pendiente", await self.choose(pilot, "3"))

    def test_monitor_does_not_use_remote_context(self):
        from odoo_dev.environment_status import _containers, _postgres, _odoo
        with patch.dict(os.environ, DOCKER_CONTEXT="remote"):
            self.assertIn("sin consultar", _containers(self.root)[0])
        self.assertIn("sin consultar", _postgres({"pg_host": "remote"}))
        with patch("odoo_dev.environment_status._http_json", return_value=(200, {"result": {"server_version": "19.0"}})):
            self.assertIn("19.0", _odoo(8069))

    async def test_load_matching_sources_then_retry(self):
        from test_delivery import source
        fake = self.root / "test-core"
        source(fake, 19)
        app = Desk(self.store, self.root)
        async with app.run_test() as pilot:
            await self.choose(pilot, "4")
            await self.choose(pilot, "/fuentes")
            app.entry.value = str(fake)
            await pilot.press("enter")
            await pilot.pause()
            self.assertEqual(self.store.get("source:19.0"), str(fake))
            # Loading sources sets next_action to delivery analysis ("7")
            await self.choose(pilot, "n")
            answer = await self.choose(pilot, "")
            self.assertIn("Entrega bloqueada", answer)
            self.assertIn("Riesgo", answer)
            self.assertNotIn("falta validar las fuentes", answer)
