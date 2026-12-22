"""End-to-end tests for unified `check` and `ship` projected to CLI and MCP (Phase 2)."""
from __future__ import annotations

from contextlib import redirect_stdout
from importlib.util import find_spec
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from odoo_dev import cli
from odoo_dev.core.contracts import Exit
from odoo_dev.core.ops_daily import build_default_registry


def _make_addon(parent: Path, name: str, series: str = "19.0") -> Path:
    addon = parent / name
    addon.mkdir(parents=True, exist_ok=True)
    (addon / "__init__.py").write_text("from . import models\n", encoding="utf-8")
    (addon / "__manifest__.py").write_text(
        f"{{\n    'name': '{name}',\n    'version': '{series}.1.0.0',\n    'author': 'Odoo Dev',\n    'depends': ['base'],\n    'license': 'LGPL-3',\n}}\n",
        encoding="utf-8",
    )
    (addon / "models").mkdir(exist_ok=True)
    (addon / "models/__init__.py").write_text("", encoding="utf-8")
    return addon


class UnifiedOperationsTests(unittest.TestCase):
    def test_check_command_ok_and_blocked_exit_codes_and_json_contract(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "clean_proj"
            addon = _make_addon(root / "addons/custom", "sales_clean", "19.0")

            # Clean project -> Exit.OK (0), status="ok", declares not_run honestly
            buf = io.StringIO()
            with redirect_stdout(buf):
                cli.main(["check", str(root), "--format", "json"])
            ok_payload = json.loads(buf.getvalue())
            self.assertEqual(ok_payload["status"], "ok")
            self.assertEqual(ok_payload["exit_code"], int(Exit.OK))
            self.assertIn("tests", " ".join(ok_payload["not_run"]).lower() + " " + " ".join(ok_payload["not_run"]).lower())
            self.assertTrue(ok_payload["next"])

            # Introduce security error -> Exit.BLOCKED (1), status="blocked"
            (addon / "models/bad.py").write_text(
                "import subprocess\ndef run(cmd):\n    return subprocess.run(cmd, shell=True)\n",
                encoding="utf-8",
            )
            buf2 = io.StringIO()
            with self.assertRaises(SystemExit) as cm:
                with redirect_stdout(buf2):
                    cli.main(["check", str(root), "--format", "json"])
            self.assertEqual(cm.exception.code, int(Exit.BLOCKED))
            blocked_payload = json.loads(buf2.getvalue())
            self.assertEqual(blocked_payload["status"], "blocked")
            self.assertGreaterEqual(len(blocked_payload["findings"]), 1)

    def test_ship_command_preview_apply_and_reader_denied_exit_code(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "ship_proj"
            _make_addon(root / "addons/custom", "billing_mod", "19.0")
            out_dir = Path(raw) / "out"

            # Default ship (without --apply) is preview-only (status="pending", Exit.OK, nothing written)
            buf = io.StringIO()
            with redirect_stdout(buf):
                cli.main(["ship", str(root), "--output", str(out_dir), "--format", "json"])
            prev = json.loads(buf.getvalue())
            self.assertEqual(prev["status"], "pending")
            self.assertEqual(prev["exit_code"], int(Exit.OK))
            self.assertIn("--apply", prev["next"])
            self.assertFalse(out_dir.exists())

            # reader role trying --apply -> Exit.DENIED (4)
            with patch.dict(os.environ, {"ODOO_WORKBENCH_ROLE": "reader"}, clear=False):
                with self.assertRaises(SystemExit) as cm:
                    cli.main(["ship", str(root), "--output", str(out_dir), "--apply", "--format", "json"])
            self.assertEqual(cm.exception.code, int(Exit.DENIED))
            self.assertFalse(out_dir.exists())

            # developer role with --apply -> exports Multi-stage bundle (.tar.gz + .env.production.example)
            buf_apply = io.StringIO()
            with patch.dict(os.environ, {"ODOO_WORKBENCH_ROLE": "developer"}, clear=False):
                with redirect_stdout(buf_apply):
                    cli.main(["ship", str(root), "--output", str(out_dir), "--apply", "--format", "json"])
            shipped = json.loads(buf_apply.getvalue())
            self.assertEqual(shipped["status"], "ok")
            self.assertEqual(shipped["exit_code"], int(Exit.OK))
            self.assertTrue(Path(shipped["data"]["archive"]).is_file())
            self.assertTrue(Path(shipped["data"]["env_file"]).is_file())

    def test_mcp_projection_exposes_only_read_operations_and_never_ship(self):
        reg = build_default_registry()
        mcp_ops = {op.mcp_name or f"odoo_{op.name}": op for op in reg.mcp_operations()}
        self.assertIn("odoo_check", mcp_ops)
        self.assertNotIn("odoo_ship", mcp_ops)
        self.assertNotIn("ship", mcp_ops)

        # Verify projection into public read-only api.OPERATIONS (works without [mcp] extra)
        from odoo_dev import api
        self.assertIn("odoo_check", api.OPERATIONS)
        self.assertNotIn("odoo_ship", api.OPERATIONS)
        self.assertNotIn("ship", api.OPERATIONS)

        # Verify actual MCP server registers odoo_check and NOT odoo_ship when [mcp] is installed
        if find_spec("mcp") is not None:
            from odoo_skills_mcp.server import create_server
            create_server.cache_clear()
            srv = create_server()
            tool_names = set(srv._tool_manager._tools.keys())
            self.assertIn("odoo_check", tool_names)
            self.assertNotIn("odoo_ship", tool_names)


if __name__ == "__main__":
    unittest.main()
