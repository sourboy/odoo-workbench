"""Unit and adversarial (Strix-style) tests for the optional local Ollama bridge (odoo-dev ask)."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from odoo_dev import cli, local_ai


class _FakeResponse:
    def __init__(self, status: int, body: bytes):
        self.status = status
        self._body = body

    def read(self, limit: int = -1) -> bytes:
        return self._body if limit < 0 else self._body[:limit]


class _FakeConnection:
    def __init__(self, responses, captured):
        self._responses = responses
        self._captured = captured

    def request(self, method, path, body=None, headers=None):
        self._captured.append((method, path, body, headers))

    def getresponse(self):
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def close(self):
        return None


class LocalAITests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        env = patch.dict(os.environ, {
            "HOME": str(self.root),
            "NO_COLOR": "1",
            "ODOO_DEV_SOURCES": str(self.root / "sources.json"),
            "OLLAMA_HOST": "",
            "ODOO_DEV_OLLAMA_MODEL": "",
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

    def test_dry_run_builds_grounded_evidence_without_network(self):
        with patch("http.client.HTTPConnection", side_effect=AssertionError("Unexpected network call")):
            raw, _ = self.invoke("ask", "¿Cómo agrego un campo calculado?", "-v", "19", "--dry-run", "--json")
            data = json.loads(raw)
            self.assertTrue(data["ok"])
            self.assertEqual(data["status"], "preview")
            self.assertTrue(data["dry_run"])
            self.assertTrue(data["local_only"])
            self.assertTrue(data["advisory_only"])
            self.assertEqual(data["runtime_validation"], "not-run")
            self.assertEqual(data["series"], "19.0")
            self.assertIn("models/odoo_fields", data["skills"])
            self.assertGreater(data["context_chars"], 100)

            compact_raw, _ = self.invoke("ask", "¿Cómo agrego un campo calculado?", "-v", "19",
                                         "--dry-run", "--format", "compact")
            compact = json.loads(compact_raw)
            self.assertIn("preview_only", compact["stop_reasons"])
            self.assertIn("tests_pending", compact["stop_reasons"])
            self.assertEqual(compact["next_actions"][0][:2], ["odoo-dev", "read"])

            human, _ = self.invoke("ask", "¿Cómo agrego un campo calculado?", "-v", "19", "--dry-run", "--text")
            self.assertIn("Asistente local (Ollama)", human)
            self.assertIn("models/odoo_fields", human)

    def test_mocked_ollama_success_and_error_modes(self):
        captured = []
        ok_body = json.dumps({"message": {"role": "assistant", "content": "Usa @api.depends y mide con odoo-dev."}}).encode("utf-8")
        responses = [
            _FakeResponse(200, ok_body),
            _FakeResponse(404, b'{"error":"model not found"}'),
            ConnectionRefusedError("connection refused"),
            _FakeResponse(200, b"x" * (local_ai.MAX_RESPONSE_BYTES + 10)),
            _FakeResponse(200, b"not-json"),
        ]

        def factory(host, port, timeout=45):
            self.assertEqual((host, port), ("127.0.0.1", 11434))
            return _FakeConnection(responses, captured)

        with patch("http.client.HTTPConnection", side_effect=factory):
            # 1. 200 OK grounded answer
            raw, _ = self.invoke("ask", "¿Cómo agrego un campo calculado?", "-v", "19", "--json")
            data = json.loads(raw)
            self.assertTrue(data["ok"])
            self.assertEqual(data["status"], "answered")
            self.assertIn("@api.depends", data["answer"])
            self.assertEqual(data["runtime_validation"], "not-run")
            method, path, sent_body, _ = captured[0]
            self.assertEqual((method, path), ("POST", "/api/chat"))
            sent = json.loads(sent_body.decode("utf-8"))
            self.assertFalse(sent["stream"])
            self.assertIn("models.Constraint", sent["messages"][1]["content"])

            # 2. 404 model not found still returns grounded skills
            raw_404, _ = self.invoke("ask", "¿Cómo agrego un campo calculado?", "-v", "19", "--json", status=1)
            d404 = json.loads(raw_404)
            self.assertFalse(d404["ok"])
            self.assertEqual(d404["status"], "model_not_found")
            self.assertIn("ollama pull", d404["error"])
            self.assertTrue(d404["skills"])

            # 3. Ollama offline returns actionable message + grounded skills
            raw_off, _ = self.invoke("ask", "¿Cómo agrego un campo calculado?", "-v", "19", "--json", status=1)
            doff = json.loads(raw_off)
            self.assertEqual(doff["status"], "ollama_unavailable")
            self.assertIn("ollama serve", doff["error"])
            self.assertTrue(doff["skills"])

            # 4. Oversized payload fails closed
            raw_big, _ = self.invoke("ask", "¿Cómo agrego un campo calculado?", "-v", "19", "--json", status=1)
            self.assertEqual(json.loads(raw_big)["status"], "too_large")

            # 5. Malformed JSON fails closed
            raw_bad, _ = self.invoke("ask", "¿Cómo agrego un campo calculado?", "-v", "19", "--json", status=1)
            self.assertEqual(json.loads(raw_bad)["status"], "invalid_response")

    def test_adversarial_strix_ssrf_and_input_validation(self):
        # Valid loopback hosts pass.
        for valid in ("http://127.0.0.1:11434", "http://localhost:11434", "http://[::1]:11434", "127.0.0.1:11434"):
            host, port, endpoint = local_ai.parse_local_host(valid)
            self.assertIn(host, local_ai.LOOPBACK_HOSTS)
            self.assertEqual(port, 11434)
            self.assertTrue(endpoint.startswith("http://"))

        # SSRF, remote hosts, embedded credentials, non-http schemes, and extra paths are rejected.
        for bad_host in (
            "http://169.254.169.254:11434",
            "http://10.0.0.1:11434",
            "http://ollama.example.com:11434",
            "https://127.0.0.1:11434",
            "http://" + "demo" + ":" + "token" + "@127.0.0.1:11434",
            "http://127.0.0.1:11434/api/chat",
            "file:///etc/passwd",
        ):
            with self.subTest(bad_host=bad_host):
                with self.assertRaises(ValueError):
                    local_ai.parse_local_host(bad_host)

        # Invalid models, timeouts, and empty questions are rejected before any network call.
        for bad_model in ("bad;id", "../model", "model with spaces"):
            with self.assertRaises(ValueError):
                local_ai.ask_ollama("pregunta", model=bad_model, dry_run=True)
        for bad_timeout in (0, 2, 999):
            with self.assertRaises(ValueError):
                local_ai.ask_ollama("pregunta", timeout=bad_timeout, dry_run=True)
        with self.assertRaises(ValueError):
            local_ai.ask_ollama("   ", dry_run=True)

    def test_ask_inherits_project_profile_and_respects_no_project(self):
        project = self.root / "app"
        project.mkdir()
        (project / ".git").mkdir()
        self.invoke("init", project, "-v", "18", "--json")
        original = Path.cwd()
        self.addCleanup(os.chdir, original)
        os.chdir(project)

        inherited = json.loads(self.invoke("ask", "vista lista", "--dry-run", "--format", "compact")[0])
        self.assertEqual(inherited["series"], "18.0")

        ignored = json.loads(self.invoke("ask", "vista lista", "--no-project", "--dry-run", "--format", "compact")[0])
        self.assertNotIn("series", ignored)
        self.assertIn("confirm_series", ignored["stop_reasons"])


if __name__ == "__main__":
    unittest.main()
