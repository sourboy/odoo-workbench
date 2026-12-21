"""Tests for coexistence of standalone/in-place workspaces and the Multi-Project Architect Hub."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from test_workspace import addon
from odoo_dev import cli


class ArchitectHubAndCoexistenceTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.hub_dir = self.root / "OdooHub"
        env = patch.dict(os.environ, {
            "HOME": str(self.root),
            "NO_COLOR": "1",
            "ODOO_DEV_SOURCES": str(self.root / ".config/odoo-dev/sources.json"),
            "ODOO_DEV_HUB": str(self.root / ".config/odoo-dev/hub.json"),
        })
        env.start()
        self.addCleanup(env.stop)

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

    def test_standalone_and_hub_coexist_with_portable_ai_docs(self):
        original_cwd = Path.cwd()
        self.addCleanup(os.chdir, original_cwd)

        # 1. Before any Hub exists, status is unconfigured and standalone in-place works.
        status0 = self.invoke("workspace", "hub", "status")
        self.assertFalse(status0["configured"])

        direct = self.root / "proyecto_directo"
        direct.mkdir()
        os.chdir(direct)
        created_direct = self.invoke("workspace", "init", ".", "-v", 19, "--docker")
        self.assertEqual(created_direct["status"], "created")
        for rel in ("AMBIENTE.md", "AGENTS.md", ".odoo-dev-project.json", "docs/context.md",
                    "docs/architecture.md", "docs/requirements.md", "addons/shared"):
            self.assertTrue((direct / rel).exists(), rel)
        mono_map = (direct / "AMBIENTE.md").read_text(encoding="utf-8")
        self.assertIn("Mono-ambiente independiente", mono_map)
        self.assertIn("http://127.0.0.1:19069/web/login", mono_map)
        self.assertIn("EDITABLE · código exclusivo de este proyecto", mono_map)
        self.assertIn("/AMBIENTE.md", (direct / ".gitignore").read_text(encoding="utf-8"))

        # Refresh updates AMBIENTE.md automatically when new OCA addons are added.
        addon(direct / "addons/oca/reporting", "report_xlsx", "19.0.1.0.0")
        self.invoke("workspace", "refresh", ".")
        refreshed_map = (direct / "AMBIENTE.md").read_text(encoding="utf-8")
        self.assertIn("addons/oca/reporting", refreshed_map)
        self.assertIn("SOLO LECTURA · repositorio OCA / terceros", refreshed_map)

        # Portable AI docs must never contain local absolute paths.
        for doc_rel in ("AGENTS.md", ".odoo-dev-project.json", "docs/context.md"):
            content = (direct / doc_rel).read_text(encoding="utf-8")
            self.assertNotIn(str(self.root), content)

        # .odoo-dev-project.json lets odoo-dev plan infer 19.0 automatically without -v.
        plan = self.invoke("plan", "Reporte de ventas")
        self.assertEqual(plan["version"], "19.0")
        os.chdir(original_cwd)

        # 2. Preview and create the Multi-Project Architect Hub.
        preview_hub = self.invoke("workspace", "hub", "init", self.hub_dir, "--preview")
        self.assertEqual(preview_hub["status"], "preview")
        self.assertFalse(self.hub_dir.exists())

        created_hub = self.invoke("workspace", "hub", "init", self.hub_dir)
        self.assertEqual(created_hub["status"], "created")
        self.assertTrue(created_hub["configured"])
        self.assertTrue((self.hub_dir / "AGENTS.md").is_file())
        self.assertTrue((self.hub_dir / "AMBIENTE.md").is_file())
        self.assertIn("Ambiente Completo Multi-Proyecto",
                      (self.hub_dir / "AMBIENTE.md").read_text(encoding="utf-8"))
        self.assertTrue((self.hub_dir / "knowledge/cases").is_dir())

        # Populate Hub catalog for 19.0: Enterprise, shared agency addon, and OCA repo.
        addon(self.hub_dir / "enterprise/19.0", "web_enterprise", "19.0.1.0")
        addon(self.hub_dir / "catalog/shared-addons/19.0", "agencia_core", "19.0.1.0.0")
        addon(self.hub_dir / "catalog/oca/19.0/reporting-engine", "report_xlsx", "19.0.1.0.0")

        # 3. Create a client workspace inside <HUB>/projects reusing Hub catalog read-only.
        retail = self.invoke(
            "workspace", "init", "cliente_retail", "-v", 19, "--docker",
            "--with-enterprise", "--with-shared", "--use-oca", "reporting-engine",
        )
        retail_root = Path(retail["root"])
        self.assertEqual(retail_root, self.hub_dir / "projects/cliente_retail-19.0")
        self.assertEqual(retail["edition"], "enterprise-externo")
        compose = (retail_root / "compose.yaml").read_text(encoding="utf-8")
        # Enterprise mount must precede core Odoo addons in --addons-path.
        self.assertIn("--addons-path=/mnt/extra-addons-0,/usr/lib/python3/dist-packages/odoo/addons,", compose)
        self.assertIn(f"{(self.hub_dir / 'enterprise/19.0').as_posix()}:/mnt/extra-addons-0:ro", compose)
        self.assertIn(f"{(self.hub_dir / 'catalog/shared-addons/19.0').as_posix()}:", compose)
        self.assertIn(f"{(self.hub_dir / 'catalog/oca/19.0/reporting-engine').as_posix()}:", compose)
        self.assertEqual(self.invoke("workspace", "check", retail_root)["status"], "checked")
        retail_map = (retail_root / "AMBIENTE.md").read_text(encoding="utf-8")
        self.assertIn("Proyecto aislado conectado a tu Ambiente Completo", retail_map)
        self.assertIn("SOLO LECTURA · Odoo Enterprise", retail_map)
        self.assertIn("SOLO LECTURA · módulos propios reutilizables", retail_map)
        # Creating a project inside <HUB>/projects also refreshes <HUB>/AMBIENTE.md!
        hub_map = (self.hub_dir / "AMBIENTE.md").read_text(encoding="utf-8")
        self.assertIn("`cliente_retail`", hub_map)

        # Hub status and workspace list automatically reflect the Hub project and catalog.
        hub_now = self.invoke("workspace", "hub", "status")
        self.assertEqual(hub_now["enterprise_series"], ["19.0"])
        self.assertEqual(hub_now["shared_addons"]["19.0"], 1)
        self.assertEqual(hub_now["oca_repos"]["19.0"], ["reporting-engine"])
        self.assertEqual(len(hub_now["projects"]), 1)
        self.assertEqual(self.invoke("workspace", "list")["projects"][0]["name"], "cliente_retail")

        # 4. Even with an active Hub, --no-hub and '.' still create standalone workspaces!
        standalone = self.invoke("workspace", "init", "suelto", "-v", 18, "--docker", "--no-hub")
        self.assertEqual(Path(standalone["root"]), self.root / "OdooProjects/suelto-18.0")
        self.assertEqual(self.invoke("workspace", "list", "--no-hub")["projects"][0]["name"], "suelto")

    def test_hub_adversarial_controls(self):
        self.invoke("workspace", "hub", "init", self.hub_dir)
        addon(self.hub_dir / "catalog/shared-addons/19.0", "agencia_core", "19.0.1.0.0")

        # Reject traversal in --use-oca and conflicting flags.
        self.invoke("workspace", "init", "malo", "-v", 19, "--docker", "--use-oca", "../escape", status=1)
        self.invoke("workspace", "init", "malo", "-v", 19, "--docker", "--hub", self.hub_dir, "--no-hub", status=1)
        self.invoke("workspace", "init", "malo", "-v", 19, "--docker", "--hub", self.hub_dir, "--home", self.root, status=1)
        self.invoke("workspace", "init", "malo", "-v", 19, "--docker", "--no-hub", "--with-shared", status=1)
        self.invoke("workspace", "init", "malo", "-v", 19, "--with-enterprise", "--community-only", status=1)

        # Reject symlinked Hub directory.
        link = self.root / "hub_link"
        link.symlink_to(self.hub_dir)
        self.invoke("workspace", "hub", "init", link, status=1)

    def test_wizard_can_initialize_full_hub_and_environment_maps(self):
        hub2 = self.root / "WizardHub"
        stream = io.StringIO()
        with patch("sys.stdin.isatty", return_value=True), redirect_stdout(stream):
            with patch("builtins.input", side_effect=["s", "19", "clinica", f"hub:{hub2}", "s"]):
                cli.main(["workspace"])
        self.assertTrue((hub2 / "AMBIENTE.md").is_file())
        self.assertTrue((hub2 / "projects/clinica-19.0/AMBIENTE.md").is_file())
        self.assertIn("`clinica`", (hub2 / "AMBIENTE.md").read_text(encoding="utf-8"))
        self.assertIn("AMBIENTE.md", stream.getvalue())


if __name__ == "__main__":
    unittest.main()
