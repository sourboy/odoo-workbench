import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib.resources import files
from pathlib import Path
from unittest.mock import patch

from odoo_skills_mcp import deployment, server
from odoo_skills_mcp.addon_validation import validate_addon

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/core/odoo_linting_cicd/assets/audit-release.sh"
IMAGE = "registry.example.org/erp@sha256:" + "a" * 64
DATABASE = "postgres@sha256:" + "b" * 64
PLATFORM = "linux/arm64"
ARGS = ["--image", IMAGE, "--platform", PLATFORM]


def project():
    return {"services": {
        "odoo": {"image": IMAGE, "user": "odoo", "read_only": True,
                 "security_opt": ["no-new-privileges:true"], "cap_drop": ["ALL"],
                 "environment": {"PASSWORD_FILE": "/run/secrets/odoo_db"},
                 "ports": [{"host_ip": "127.0.0.1", "target": 8069}]},
        "db": {"image": DATABASE, "security_opt": ["no-new-privileges=true"]},
    }}


class SecurityTests(unittest.TestCase):
    def test_bundled_release_policy_matches_reviewed_copy(self):
        bundled = files("odoo_dev").joinpath("skills")
        if bundled.is_dir():
            self.assertEqual(bundled.joinpath("core/odoo_linting_cicd/assets/audit-release.sh").read_bytes(),
                             SCRIPT.read_bytes())

    @unittest.skipUnless(shutil.which("docker"), "Docker Compose required")
    def test_development_compose_has_limited_privileges_and_cannot_be_promoted(self):
        probe = subprocess.run(["docker", "compose", "version"], capture_output=True, timeout=10)
        if probe.returncode:
            self.skipTest("Docker CLI presente sin complemento Compose. CI exige docker compose version.")
        compose = ROOT / "skills/devops/odoo_infrastructure/assets/compose.dev.yaml"
        proc = subprocess.run(["docker", "compose", "-f", str(compose), "config", "--format", "json"],
                              check=True, text=True, capture_output=True, timeout=15)
        config = json.loads(proc.stdout)
        app, db = config["services"]["odoo"], config["services"]["db"]
        self.assertFalse(db.get("ports"))
        self.assertEqual(app["ports"][0]["host_ip"], "127.0.0.1")
        self.assertEqual([s["source"] for s in app["secrets"]], ["odoo_db"])
        self.assertEqual(app["environment"]["PASSWORD_FILE"], "/run/secrets/odoo_db")
        self.assertIn("NOSUPERUSER NOCREATEDB NOCREATEROLE", config["configs"]["init_roles"]["content"])
        result = deployment.check_compose(config, IMAGE, "odoo", PLATFORM)
        self.assertEqual(set(result["findings"]), {"odoo.image_digest", "odoo.candidate_mismatch",
                                                   "odoo.host_mount", "db.image_digest"})

    def test_unsafe_xml_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "__manifest__.py").write_text("{'version': '19.0.1.0.0'}")
            (root / "sample.xml").write_text("<!DOCTYPE odoo><odoo/>")
            result = validate_addon(root, "19")
            self.assertFalse(result["ok"])
            self.assertEqual("xml.unsafe", result["findings"][0]["rule"])

    def test_mcp_routes_and_requires_security_before_release(self):
        for area in ["CI/CD", "cicd", "despliegue", "Docker"]:
            checklist = server.get_audit_checklist(area)
            self.assertIn("BLOCKED", checklist)
            self.assertIn("security-gates.md", checklist)
        for series in range(15, 21):
            task = "auditoría de seguridad en CI/CD antes de desplegar Docker"
            skills = server.find_skill_for_task(task, str(series), 2)
            self.assertIn("core/odoo_linting_cicd", skills)
            self.assertIn("devops/odoo_infrastructure", skills)
            plan = json.loads(server.get_development_blueprint(task, str(series)))
            self.assertIn("Block deployment", plan["deployment"])
            reference = server.read_skill_reference("odoo_linting_cicd", "security-gates.md", str(series))
            self.assertIn("audit-release.sh", reference)
            self.assertNotIn("Code withheld", reference)

    def test_private_project_and_candidate(self):
        report = deployment.check_compose(project(), IMAGE, "odoo", PLATFORM)
        self.assertTrue(report["ok"])
        self.assertEqual(set(report["images"]), {IMAGE, DATABASE})
        self.assertEqual(report["scope"], "compose-static")

    def test_blocks_unsafe_runtime_and_unverified_images(self):
        for service, change, rule in [
            ("odoo", {"image": "odoo:latest"}, "image_digest"),
            ("odoo", {"image": DATABASE}, "candidate_mismatch"),
            ("odoo", {"platform": "linux/amd64"}, "platform_mismatch"),
            ("db", {"image": "postgres:17"}, "image_digest"),
            ("db", {"ports": [{"target": 5432, "host_ip": "127.0.0.1"}]}, "published_ports"),
            ("odoo", {"ports": [{"target": 8069}]}, "published_ports"),
            ("odoo", {"user": "0:100"}, "non_root_user"),
            ("odoo", {"user": "root"}, "non_root_user"),
            ("odoo", {"read_only": False}, "read_only"),
            ("odoo", {"cap_drop": []}, "cap_drop_all"),
            ("odoo", {"cap_add": ["SYS_ADMIN"]}, "cap_add"),
            ("db", {"privileged": True}, "privileged"),
            ("odoo", {"network_mode": "host"}, "network_mode"),
            ("odoo", {"security_opt": ["seccomp=unconfined"]}, "security_opt"),
            ("odoo", {"security_opt": []}, "no_new_privileges"),
            ("odoo", {"use_api_socket": True}, "use_api_socket"),
            ("odoo", {"volumes": [{"type": "bind", "source": "/var/run/docker.sock",
                                    "read_only": True}]}, "host_mount"),
            ("db", {"environment": {"POSTGRES_PASSWORD": "private-value"}}, "sensitive_environment"),
        ]:
            with self.subTest(change=change):
                config = project()
                config["services"][service].update(change)
                report = deployment.check_compose(config, IMAGE, "odoo", PLATFORM)
                self.assertFalse(report["ok"])
                self.assertIn(f"{service}.{rule}", report["findings"])
                self.assertFalse(report["images"])
                self.assertNotIn("private-value", json.dumps(report))

    def test_cli_fails_closed_without_disclosing_input(self):
        for payload in ["", "private-value", "{}", "null", '{"services":{"odoo":42}}']:
            output = io.StringIO()
            with patch("sys.stdin", io.StringIO(payload)), redirect_stderr(output), redirect_stdout(output):
                with self.assertRaises(SystemExit) as exc:
                    deployment.main(ARGS)
            self.assertNotEqual(exc.exception.code, 0)
            self.assertNotIn("private-value", output.getvalue())

    @unittest.skipUnless(shutil.which("jq") and shutil.which("bash"), "Bash and jq required")
    def test_release_script_fails_closed_for_incomplete_or_failed_scans(self):
        # Simulate the registry and scanner, never communicate with the real daemon.
        with tempfile.TemporaryDirectory() as folder:
            def stub(name, body):
                path = Path(folder) / name
                path.write_text("#!/bin/sh\nset -eu\n" + body)
                path.chmod(0o700)

            stub("odoo-dev", 'cat; exit "$POLICY_STATUS"')
            stub("trivy", """
if [ "$1" = version ]; then
  echo "{\\"VulnerabilityDB\\":{\\"NextUpdate\\":\\"$EXPIRY\\"}}"
elif [ "$3" = --download-db-only ]; then
  exit 0
else
  for last in "$@"; do :; done
  echo "$last" >> "$SCANS"
  echo "$SCAN" > scan.json
  exit "$SCAN_STATUS"
fi
""")
            clean = {"Class": "os-pkgs", "Packages": [{}]}
            report = json.dumps(deployment.check_compose(project(), IMAGE, "odoo", PLATFORM))
            for change, overrides, approved in [
                ({}, {}, True),
                ({"Vulnerabilities": [{"Severity": "MEDIUM"}]}, {}, True),
                ({"Vulnerabilities": [{"Severity": "HIGH"}]}, {}, False),
                ({"Vulnerabilities": [{"Severity": "CRITICAL"}]}, {}, False),
                ({"Secrets": [{"Match": "private-value", "Severity": "LOW"}]}, {}, False),
                ({"Packages": []}, {}, False),
                ({}, {"EXPIRY": "2020-01-01T00:00:00Z"}, False),
                ({}, {"SCAN_STATUS": "1"}, False),
                ({}, {"POLICY_STATUS": "1"}, False),
                ({}, {"SCAN": ""}, False),
            ]:
                with self.subTest(change=change, overrides=overrides):
                    scans = Path(folder) / "scans"
                    scans.write_text("")
                    env = dict(os.environ, PATH=folder + os.pathsep + os.environ["PATH"],
                               SCANS=str(scans), SCAN=json.dumps({"Results": [clean | change]}),
                               POLICY_STATUS="0", SCAN_STATUS="0", EXPIRY="2099-01-01T00:00:00Z")
                    proc = subprocess.run(["bash", str(SCRIPT), *ARGS], text=True, input=report,
                                          env=env | overrides, capture_output=True, timeout=10)
                    self.assertEqual(proc.returncode == 0, approved, proc.stderr)
                    self.assertNotIn("private-value", proc.stdout + proc.stderr)
                    if approved:
                        self.assertEqual(set(scans.read_text().splitlines()), {IMAGE, DATABASE})
