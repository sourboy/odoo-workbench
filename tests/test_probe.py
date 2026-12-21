"""Unit and adversarial (Strix-style) tests for read-only live inspection (odoo-dev probe)."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from odoo_dev import cli, probe


class _FakeHTTPResponse:
    def __init__(self, status: int, body: bytes):
        self.status = status
        self._body = body

    def read(self, limit: int = -1) -> bytes:
        return self._body if limit < 0 else self._body[:limit]


class _FakeHTTPConn:
    def __init__(self, router, captured):
        self._router = router
        self._captured = captured
        self._last = None

    def request(self, method, path, body=None, headers=None):
        self._captured.append((method, path, body, headers or {}))
        self._last = self._router(method, path, body, headers or {})

    def getresponse(self):
        return self._last

    def close(self):
        return None


class ProbeTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.profiles_file = self.root / "probe-profiles.json"
        self.secret_val = "SECRET_CANARY_TOKEN_98765"
        env = patch.dict(os.environ, {
            "HOME": str(self.root),
            "NO_COLOR": "1",
            "ODOO_DEV_SOURCES": str(self.root / "sources.json"),
            "ODOO_DEV_PROFILES": str(self.profiles_file),
            "ODOO_TEST_TOKEN": self.secret_val,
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

    def test_profile_lifecycle_permissions_and_symlink_rejection(self):
        # Preview does not write.
        prev = json.loads(self.invoke(
            "probe", "profile", "add", "dev19", "--url", "http://127.0.0.1:8069",
            "--db", "tienda_19", "--token-env", "ODOO_TEST_TOKEN", "--dry-run", "--json"
        )[0])
        self.assertEqual(prev["status"], "would_save")
        self.assertFalse(self.profiles_file.exists())

        # Save creates 0600 file and never stores secret value.
        saved = json.loads(self.invoke(
            "probe", "profile", "add", "dev19", "--url", "http://127.0.0.1:8069",
            "--db", "tienda_19", "--token-env", "ODOO_TEST_TOKEN", "--json"
        )[0])
        self.assertEqual(saved["status"], "saved")
        self.assertTrue(self.profiles_file.is_file())
        self.assertNotIn(self.secret_val, self.profiles_file.read_text(encoding="utf-8"))
        if os.name == "posix":
            self.assertEqual(self.profiles_file.stat().st_mode & 0o077, 0)

        listing = json.loads(self.invoke("probe", "profile", "list", "--json")[0])
        self.assertEqual(len(listing["profiles"]), 1)
        self.assertTrue(listing["profiles"][0]["token_present"])

        # Remove works cleanly.
        removed = json.loads(self.invoke("probe", "profile", "remove", "dev19", "--json")[0])
        self.assertEqual(removed["status"], "removed")
        self.assertEqual(json.loads(self.invoke("probe", "profile", "list", "--json")[0])["profiles"], [])

        # Symlink target must be rejected.
        outside = self.root / "outside.json"
        outside.write_text('{"schema": 1, "profiles": {}}', encoding="utf-8")
        self.profiles_file.unlink()
        self.profiles_file.symlink_to(outside)
        self.invoke("probe", "profile", "list", "--json", status=1)

    def test_json2_live_inspection_never_leaks_secret(self):
        self.invoke("probe", "profile", "add", "dev19", "--url", "http://127.0.0.1:8069",
                    "--db", "tienda_19", "--token-env", "ODOO_TEST_TOKEN", "--json")
        captured = []

        def router(method, path, body, headers):
            if path == "/web/webclient/version_info":
                return _FakeHTTPResponse(200, json.dumps({
                    "result": {"server_version": "19.0", "server_serie": "19.0"}
                }).encode("utf-8"))
            self.assertEqual(headers.get("Authorization"), f"Bearer {self.secret_val}")
            self.assertEqual(headers.get("X-Odoo-Database"), "tienda_19")
            if path == "/json/2/ir.module.module/search_read":
                return _FakeHTTPResponse(200, json.dumps({
                    "result": [{"name": "base", "state": "installed", "installed_version": "19.0.1.3"}]
                }).encode("utf-8"))
            if path == "/json/2/res.partner/fields_get":
                return _FakeHTTPResponse(200, json.dumps({
                    "result": {
                        "name": {"type": "char", "string": "Name", "required": True, "readonly": False, "store": True},
                        "country_id": {"type": "many2one", "string": "Country", "relation": "res.country", "store": True},
                    }
                }).encode("utf-8"))
            if path == "/json/2/res.partner/get_view":
                return _FakeHTTPResponse(200, json.dumps({
                    "result": {"id": 42, "name": "res.partner.form", "arch": "<form><field name='name'/></form>"}
                }).encode("utf-8"))
            if path == "/json/2/res.partner/search_read":
                return _FakeHTTPResponse(200, json.dumps({
                    "result": [{"id": 1, "display_name": "Acme"}]
                }).encode("utf-8"))
            return _FakeHTTPResponse(404, b"{}")

        with patch("http.client.HTTPConnection", side_effect=lambda h, p, timeout=20: _FakeHTTPConn(router, captured)):
            chk_raw, _ = self.invoke("probe", "check", "--profile", "dev19", "--json")
            chk = json.loads(chk_raw)
            self.assertTrue(chk["ok"])
            self.assertEqual(chk["protocol_used"], "json2")
            self.assertEqual(chk["server_version"], "19.0")
            self.assertNotIn(self.secret_val, chk_raw)

            mods = json.loads(self.invoke("probe", "modules", "--profile", "dev19", "--json")[0])
            self.assertEqual(mods["count"], 1)
            self.assertEqual(mods["modules"][0]["name"], "base")

            flds = json.loads(self.invoke("probe", "fields", "res.partner", "--profile", "dev19",
                                          "--filter", "country", "--json")[0])
            self.assertEqual(flds["count"], 1)
            self.assertEqual(flds["fields"][0]["relation"], "res.country")

            vw = json.loads(self.invoke("probe", "view", "res.partner", "--type", "form",
                                        "--profile", "dev19", "--json")[0])
            self.assertEqual(vw["view_id"], 42)
            self.assertIn("<form>", vw["arch"])

            srch = json.loads(self.invoke("probe", "search", "res.partner", "--domain", '[["is_company","=",true]]',
                                          "--fields", "id,display_name", "--limit", "5",
                                          "--profile", "dev19", "--json")[0])
            self.assertEqual(srch["count"], 1)
            self.assertEqual(srch["records"][0]["display_name"], "Acme")

            # Human view renders cleanly without leaking secret.
            human, _ = self.invoke("probe", "fields", "res.partner", "--profile", "dev19", "--text")
            self.assertIn("country_id", human)
            self.assertNotIn(self.secret_val, human)

    def test_xmlrpc_fallback_for_odoo_18(self):
        self.invoke("probe", "profile", "add", "dev18", "--url", "http://127.0.0.1:8069",
                    "--db", "tienda_18", "--login", "admin", "--token-env", "ODOO_TEST_TOKEN", "--json")

        class _FakeCommon:
            def version(self):
                return {"server_version": "18.0", "server_serie": "18.0"}

            def authenticate(self, db, login, secret, ctx):
                return 2 if (db == "tienda_18" and login == "admin" and secret == "SECRET_CANARY_TOKEN_98765") else False

        class _FakeObject:
            def execute_kw(self, db, uid, secret, model, method, args, kwargs):
                if model == "res.partner" and method == "fields_get":
                    return {"vat": {"type": "char", "string": "Tax ID", "store": True}}
                return []

        def fake_proxy(target, endpoint, timeout):
            return _FakeCommon() if endpoint == "/xmlrpc/2/common" else _FakeObject()

        with patch.object(probe, "_http_json", side_effect=ConnectionError("no jsonrpc")), \
                patch.object(probe, "_xmlrpc_proxy", side_effect=fake_proxy):
            res = json.loads(self.invoke("probe", "fields", "res.partner", "--profile", "dev18", "--json")[0])
            self.assertTrue(res["ok"])
            self.assertEqual(res["protocol_used"], "xmlrpc")
            self.assertEqual(res["fields"][0]["name"], "vat")

    def test_adversarial_strix_readonly_and_ssrf_blocks(self):
        # Strictly read-only: write methods must always be rejected.
        target = probe._resolve_target(url="http://127.0.0.1:8069", database="demo",
                                       token_env="ODOO_TEST_TOKEN", protocol="json2")
        for forbidden in ("create", "write", "unlink", "action_confirm", "sudo", "load"):
            with self.subTest(method=forbidden):
                with self.assertRaises(ValueError):
                    probe._call_readonly(target, "res.partner", forbidden)

        # Remote plain HTTP, cloud metadata IPs, embedded credentials, and non-http schemes blocked.
        for bad_url in (
            "http://staging.example.com:8069",
            "http://169.254.169.254",
            "https://169.254.169.254",
            "https://metadata.google.internal",
            "https://" + "u" + ":" + "p" + "@staging.example.com",
            "https://staging.example.com/web/login",
            "file:///etc/passwd",
        ):
            with self.subTest(bad_url=bad_url):
                with self.assertRaises(ValueError):
                    probe.validate_url(bad_url)

        # Remote HTTPS is allowed.
        scheme, host, port, norm = probe.validate_url("https://staging.example.com")
        self.assertEqual((scheme, host, port, norm), ("https", "staging.example.com", 443, "https://staging.example.com"))

        # Reject invalid models, fields, limits, and non-list domains.
        with self.assertRaises(ValueError):
            probe.probe_fields("res.partner;DROP", url="http://127.0.0.1:8069",
                               database="demo", token_env="ODOO_TEST_TOKEN", dry_run=True)
        with self.assertRaises(ValueError):
            probe.probe_search("res.partner", limit=500, url="http://127.0.0.1:8069",
                               database="demo", token_env="ODOO_TEST_TOKEN", dry_run=True)
        with self.assertRaises(ValueError):
            probe.probe_search("res.partner", domain_json='{"not": "list"}', url="http://127.0.0.1:8069",
                               database="demo", token_env="ODOO_TEST_TOKEN", dry_run=True)
        with self.assertRaises(ValueError):
            probe.probe_search("res.partner", fields_csv="id,bad-field!", url="http://127.0.0.1:8069",
                               database="demo", token_env="ODOO_TEST_TOKEN", dry_run=True)


if __name__ == "__main__":
    unittest.main()
