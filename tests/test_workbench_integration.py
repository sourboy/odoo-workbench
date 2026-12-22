"""Cross-surface integration tests: Terminal CLI, Owl 3 Panel, MCP Server and Skills."""
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import find_spec
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from odoo_dev import api, brand, cli, panel, skill_install


class WorkbenchIntegrationTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        env = patch.dict(
            os.environ,
            {
                "HOME": str(self.root),
                "NO_COLOR": "1",
                "COLUMNS": "88",
                "ODOO_DEV_SOURCES": str(self.root / "sources.json"),
            },
        )
        env.start()
        self.addCleanup(env.stop)

    def invoke(self, *args, status=0, cwd=None):
        prev = Path.cwd()
        if cwd is not None:
            os.chdir(cwd)
        out, err = io.StringIO(), io.StringIO()
        try:
            with redirect_stdout(out), redirect_stderr(err), patch("sys.stdin", io.StringIO("")):
                try:
                    cli.main(list(map(str, args)))
                except SystemExit as exc:
                    self.assertEqual(exc.code, status, (err.getvalue() + out.getvalue())[:400])
                else:
                    self.assertEqual(status, 0, out.getvalue()[:400])
        finally:
            os.chdir(prev)
        return out.getvalue(), err.getvalue()

    def test_terminal_skills_and_brand_identity_agree(self):
        ver, err = self.invoke("--version")
        self.assertFalse(err)
        self.assertIn(brand.PRODUCT_NAME, ver)
        self.assertIn(brand.COMPAT_NAME, ver)

        welcome, err = self.invoke()
        self.assertFalse(err)
        self.assertIn(brand.BANNER_TITLE, welcome)

        doc_out, err = self.invoke("doctor", "--json")
        self.assertFalse(err)
        doctor = json.loads(doc_out)
        self.assertTrue(doctor["ok"])
        self.assertEqual(doctor["product"], brand.PRODUCT_NAME)
        self.assertTrue(doctor["surfaces"]["cli"])
        self.assertTrue(doctor["surfaces"]["panel"])
        self.assertTrue(doctor["surfaces"]["skills"])
        self.assertEqual(doctor["operations"], len(api.OPERATIONS))

        skill_text = skill_install.BUNDLED.read_text(encoding="utf-8")
        self.assertIn("Odoo Workbench", skill_text)
        self.assertIn("odoo-workbench", skill_text)
        self.assertIn("odoo-dev", skill_text)

    def test_terminal_workspace_and_panel_share_detection_and_branding(self):
        ws = self.root / "shop_19"
        (ws / "addons/custom").mkdir(parents=True)
        (ws / ".odoo-dev.json").write_text(
            json.dumps({"name": "shop_19", "series": "19.0", "database": "shop_19", "port": 8069, "mode": "docker"}),
            encoding="utf-8",
        )
        out, err = self.invoke("new", "sale_badge", "--json", cwd=ws)
        self.assertFalse(err)
        created = json.loads(out)
        self.assertTrue(created["ok"])
        self.assertEqual(created["series"], "19.0")
        self.assertTrue((ws / "addons/custom/sale_badge/__manifest__.py").is_file())

        snap_out, err = self.invoke("panel", str(ws / "addons/custom"), "--json", cwd=ws)
        self.assertFalse(err)
        snap = json.loads(snap_out)
        self.assertEqual(snap["series"], "19.0")
        self.assertEqual(snap["tests_and_i18n"]["addon_count"], 1)

        html = panel.render_panel_html(snap)
        self.assertIn("Odoo Workbench · Centro Visual Owl 3 (19.0)", html)
        self.assertIn("<h1>Odoo Workbench · Centro Visual</h1>", html)

    @unittest.skipUnless(find_spec("mcp") is not None, "optional [mcp] extra not installed")
    def test_terminal_and_mcp_expose_identical_operations(self):
        import asyncio
        from odoo_skills_mcp import server as mcp_server

        tools_out, err = self.invoke("tools", "--json")
        self.assertFalse(err)
        cli_ops = set(json.loads(tools_out))

        mcp = mcp_server.create_server()
        mcp_tools = asyncio.run(mcp.list_tools())
        mcp_names = {tool.name for tool in mcp_tools}
        self.assertEqual(cli_ops, mcp_names)
        self.assertIn("Odoo Workbench", mcp.instructions or "")

        out = io.StringIO()
        with redirect_stdout(out), patch("sys.argv", ["odoo-skills-mcp", "doctor", "--json"]):
            mcp_server.main()
        delegated = json.loads(out.getvalue())
        self.assertTrue(delegated["ok"])
        self.assertEqual(delegated["product"], brand.PRODUCT_NAME)
