"""Read-only Owl 3 panel: offline export, strict CSP, loopback-only GET server, no secret leaks."""
from contextlib import redirect_stderr, redirect_stdout
import http.client
import io
import json
import os
from pathlib import Path
import re
import socket
import stat
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from odoo_dev import cli, panel

SECRET = "s3cr3t-never-shown-7f2c"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def demo_addons(root: Path) -> Path:
    mod = root / "sale_demo"
    write(mod / "__manifest__.py", repr({
        "name": "Sale Demo", "version": "19.0.1.0.0", "license": "LGPL-3",
        "depends": ["sale"], "data": ["security/ir.model.access.csv"],
    }))
    write(mod / "__init__.py", "from . import models, controllers\n")
    write(mod / "models/__init__.py", "from . import sale_order\n")
    write(mod / "models/sale_order.py", (
        "from odoo import fields, models\n\n\n"
        "class SaleOrder(models.Model):\n"
        "    _inherit = 'sale.order'\n\n"
        "    x_note = fields.Char()\n\n"
        "    def action_demo(self):\n"
        "        self.env.cr.execute(\"SELECT id FROM sale_order WHERE name = '%s'\" % self.name)\n"
        "        return self.sudo().write({'x_note': 'ok'})\n"
    ))
    write(mod / "controllers/__init__.py", "from . import main\n")
    write(mod / "controllers/main.py", (
        "from odoo import http\n\n\n"
        "class Demo(http.Controller):\n"
        "    @http.route('/demo', auth='public', csrf=False, methods=['POST'])\n"
        "    def demo(self, **kw):\n"
        "        return 'ok'\n"
    ))
    write(mod / "security/ir.model.access.csv",
          "id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\n")
    write(mod / "tests/__init__.py", "from . import test_demo\n")
    write(mod / "tests/test_demo.py", (
        "from odoo.tests.common import TransactionCase\n\n\n"
        "class TestDemo(TransactionCase):\n"
        "    def test_one(self):\n        pass\n\n"
        "    def test_two(self):\n        pass\n"
    ))
    # Private material next to the code: the panel may report that it exists, never its value.
    write(root / ".secrets/odoo_db", SECRET)
    write(root / "config/local.conf", f"[options]\nadmin_passwd = {SECRET}\n")
    return root


def tree_state(root: Path) -> dict:
    return {
        str(p.relative_to(root)): (p.stat().st_mtime_ns, p.stat().st_size)
        for p in sorted(root.rglob("*")) if p.is_file()
    }


class PanelTestBase(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.addons = demo_addons(self.tmp / "addons")
        env = patch.dict(os.environ, {
            "HOME": str(self.tmp),
            "NO_COLOR": "1",
            "ODOO_DEV_SOURCES": str(self.tmp / ".config/odoo-dev/sources.json"),
            "ODOO_DEV_HUB": str(self.tmp / ".config/odoo-dev/hub.json"),
        })
        env.start()
        self.addCleanup(env.stop)


class PanelSnapshotTests(PanelTestBase):
    def test_snapshot_aggregates_security_tests_graph_and_never_approves(self):
        before = tree_state(self.addons)
        snap = panel.collect_panel_data(self.addons, "19")
        self.assertEqual(before, tree_state(self.addons), "the panel must not touch the inspected tree")

        self.assertTrue(snap["read_only"])
        self.assertEqual(snap["series"], "19.0")
        self.assertEqual(snap["environment"]["kind"], "addons-folder")
        rules = {f["rule"] for f in snap["security_and_style"]["findings"]}
        self.assertTrue({"sql.dynamic", "http.csrf_disabled", "http.public_route"} <= rules, rules)
        self.assertGreater(snap["graph"]["node_count"], 0)

        tests = snap["tests_and_i18n"]
        self.assertEqual((tests["addon_count"], tests["with_tests"], tests["total_test_methods"]), (1, 1, 2))
        module = tests["modules"][0]
        self.assertEqual((module["test_files"], module["test_classes"]), (1, 1))

        # Static detection is never presented as runtime evidence or a release approval.
        self.assertEqual(snap["runtime_validation"], "not-run")
        self.assertEqual(snap["delivery"]["release_status"], "blocked")
        runtime = next(c for c in snap["delivery"]["checklist"] if c["id"] == "runtime_ci")
        self.assertFalse(runtime["ok"])

    def test_secret_values_never_reach_snapshot_or_html(self):
        snap = panel.collect_panel_data(self.addons, "19")
        self.assertNotIn(SECRET, json.dumps(snap))
        self.assertNotIn(SECRET, panel.render_panel_html(snap))

    def test_rejects_missing_or_symlinked_root(self):
        with self.assertRaises(ValueError):
            panel.collect_panel_data(self.tmp / "missing", "19")
        link = self.tmp / "link"
        link.symlink_to(self.addons, target_is_directory=True)
        with self.assertRaises(ValueError):
            panel.collect_panel_data(link, "19")


class PanelHtmlTests(PanelTestBase):
    def test_html_is_offline_and_scripts_are_pinned_by_hash(self):
        html = panel.render_panel_html(panel.collect_panel_data(self.addons, "19"))
        csp = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', html).group(1)
        script_src = next(part for part in csp.split(";") if part.strip().startswith("script-src"))
        self.assertNotIn("unsafe-inline", script_src)
        self.assertNotIn("unsafe-eval", csp)
        self.assertIn("default-src 'none'", csp)
        _css, owl_js, app_js = panel._load_ui_assets()
        for source in (owl_js, app_js):
            self.assertIn(panel._script_hash(source), script_src)
            self.assertIn(f"<script>{source}</script>", html)
        # No external resources: nothing to fetch from a CDN or tracker.
        self.assertIsNone(re.search(r'(src|href)\s*=\s*["\']?https?://', html))
        self.assertNotIn("eval(", owl_js + app_js)
        self.assertNotIn("new Function(", owl_js + app_js)

    def test_embedded_json_cannot_close_the_script_tag(self):
        hostile = "</script><script>alert(1)</script>&"
        html = panel.render_panel_html({"series": "19.0", "note": hostile})
        self.assertNotIn(hostile, html)
        data = re.search(r'id="odoo-dev-panel-data">(.*?)</script>', html, re.S).group(1)
        self.assertEqual(json.loads(data)["note"], hostile)

    def test_templates_are_valid_xml_without_raw_ampersands(self):
        # Regression: `&&` inside an xml`` template breaks DOMParser and renders a blank panel.
        app_js = (panel.ASSETS_DIR / "panel_app.js").read_text(encoding="utf-8")
        templates = re.findall(r"xml`(.*?)`;", app_js, re.S)
        self.assertTrue(templates)
        for template in templates:
            markup = re.sub(r"<!--.*?-->", "", template, flags=re.S)
            self.assertIsNone(re.search(r"&(?!(amp|lt|gt|quot|apos|#\d+);)", markup))
            # Colors live in panel.css tokens (light-dark()), never hard-coded in the markup.
            self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,8}\b", markup))
            self.assertNotIn(' style="', markup)

    def test_styles_follow_tokens_with_dark_mode(self):
        css = (panel.ASSETS_DIR / "panel.css").read_text(encoding="utf-8")
        self.assertIn("color-scheme: light dark", css)
        self.assertIn("--color-accent: light-dark(", css)
        self.assertNotIn("@import", css)
        self.assertIsNone(re.search(r"url\(\s*['\"]?https?:", css))


class PanelExportTests(PanelTestBase):
    def test_export_writes_private_file_and_only_replaces_previous_panels(self):
        dest = self.tmp / "out/panel.html"
        preview = panel.export_panel_html(self.addons, dest, "19", dry_run=True)
        self.assertTrue(preview["dry_run"])
        self.assertFalse(dest.exists())

        result = panel.export_panel_html(self.addons, dest, "19")
        self.assertEqual(result["exported_html"], str(dest.resolve()))
        self.assertEqual(stat.S_IMODE(dest.stat().st_mode), 0o600)
        self.assertIn('content="odoo-dev-private-map"', dest.read_text(encoding="utf-8")[:512])
        panel.export_panel_html(self.addons, dest, "19")  # refreshing its own export is allowed

        foreign = self.tmp / "out/notes.html"
        foreign.write_text("<p>mine</p>", encoding="utf-8")
        with self.assertRaises(ValueError):
            panel.export_panel_html(self.addons, foreign, "19")
        self.assertEqual(foreign.read_text(encoding="utf-8"), "<p>mine</p>")
        with self.assertRaises(ValueError):
            panel.export_panel_html(self.addons, self.tmp / "out/panel.txt", "19")

    def test_cli_export_and_loopback_guard(self):
        dest = self.tmp / "cli-panel.html"
        out = io.StringIO()
        with redirect_stdout(out):
            cli.main(["panel", str(self.addons), "-v", "19", "--export", str(dest), "--json"])
        payload = json.loads(out.getvalue())
        self.assertTrue(payload["read_only"])
        self.assertTrue(dest.is_file())

        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err), self.assertRaises(SystemExit) as exc:
            cli.main(["panel", str(self.addons), "-v", "19", "--serve", "--host", "0.0.0.0", "--json"])
        self.assertNotEqual(exc.exception.code, 0)
        for host in ("0.0.0.0", "192.168.1.10", "::"):
            with self.assertRaises(ValueError):
                panel._validate_loopback(host, 8765)
        with self.assertRaises(ValueError):
            panel._validate_loopback("127.0.0.1", 80)


class PanelServerTests(PanelTestBase):
    def start(self, host="127.0.0.1"):
        server = panel.make_panel_server(self.addons, "19", host=host, port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def stop():
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

        self.addCleanup(stop)
        return server.server_address[1]

    def request(self, port, method="GET", path="/", host=None, address="127.0.0.1"):
        conn = http.client.HTTPConnection(address, port, timeout=30)
        self.addCleanup(conn.close)
        headers = {"Host": host} if host else {}
        conn.request(method, path, body=b"x" if method in ("POST", "PUT") else None, headers=headers)
        resp = conn.getresponse()
        return resp.status, dict(resp.getheaders()), resp.read()

    def test_get_only_loopback_server(self):
        before = tree_state(self.addons)
        port = self.start()

        status, headers, body = self.request(port, path="/")
        self.assertEqual(status, 200)
        self.assertIn("script-src 'sha256-", headers["Content-Security-Policy"])
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIn(b'id="odoo-dev-panel-data"', body)

        status, _headers, body = self.request(port, path="/api/snapshot")
        self.assertEqual(status, 200)
        snap = json.loads(body)
        self.assertTrue(snap["live_api"])
        self.assertNotIn(SECRET, body.decode("utf-8"))

        for method in ("POST", "PUT", "DELETE", "PATCH", "OPTIONS"):
            status, headers, _body = self.request(port, method=method, path="/api/snapshot")
            self.assertEqual((status, headers.get("Allow")), (405, "GET"), method)
        self.assertEqual(self.request(port, path="/etc/passwd")[0], 404)
        self.assertEqual(before, tree_state(self.addons))

    def test_foreign_host_header_is_rejected(self):
        port = self.start()
        self.assertEqual(self.request(port, host=f"localhost:{port}")[0], 200)
        for host in (f"evil.example:{port}", "evil.example", f"192.168.1.10:{port}"):
            self.assertEqual(self.request(port, path="/api/snapshot", host=host)[0], 403, host)

    def test_ipv6_loopback(self):
        if not socket.has_ipv6:
            self.skipTest("IPv6 not available")
        try:
            port = self.start(host="::1")
        except OSError as exc:
            self.skipTest(f"cannot bind ::1: {exc}")
        self.assertEqual(panel.panel_url("::1", port), f"http://[::1]:{port}/")
        status, _headers, _body = self.request(port, host=f"[::1]:{port}", address="::1")
        self.assertEqual(status, 200)


if __name__ == "__main__":
    unittest.main()
