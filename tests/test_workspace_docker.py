"""Functional and adversarial (Strix-style) tests for multi-OS --docker workspaces."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from test_workspace import addon
from odoo_dev import cli, deployment, workspace


class DockerWorkspaceTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / "proyectos"
        env = patch.dict(os.environ, {
            "HOME": str(self.root),
            "NO_COLOR": "1",
            "ODOO_DEV_SOURCES": str(self.root / "empty-sources.json"),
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

    def init_docker(self, *args, name="tienda", version=18, status=0):
        return self.invoke("workspace", "init", name, "-v", version, "--docker",
                           "--home", self.home, *args, status=status)

    def test_docker_preview_create_hardening_and_refresh(self):
        preview = self.init_docker("--preview")
        self.assertEqual(preview["status"], "preview")
        self.assertEqual(preview["settings"]["mode"], "docker")
        self.assertFalse(self.home.exists())

        created = self.init_docker()
        self.assertEqual(created["status"], "created")
        root = Path(created["root"])
        compose = (root / "compose.yaml").read_text(encoding="utf-8")
        pg_secret = (root / ".secrets/pg_admin").read_text(encoding="utf-8").strip()
        db_secret = (root / ".secrets/odoo_db").read_text(encoding="utf-8").strip()

        # Secrets must never leak into CLI output and .secrets/ must be restricted.
        self.assertNotIn(pg_secret, json.dumps(created))
        self.assertNotIn(db_secret, json.dumps(created))
        if os.name == "posix":
            self.assertEqual((root / ".secrets").stat().st_mode & 0o077, 0)
            self.assertEqual((root / "odoo-local").stat().st_mode & 0o100, 0o100)

        # Verify Docker hardening controls in compose.yaml.
        for expected in (
            "image: odoo:18.0",
            "image: postgres:17-alpine",
            "user: odoo",
            "cap_drop: [ALL]",
            'security_opt: ["no-new-privileges:true"]',
            "read_only: true",
            "/tmp:rw,nosuid,nodev",
            "127.0.0.1:${ODOO_DEV_PORT:-18069}:8069",
            "NOSUPERUSER NOCREATEDB NOCREATEROLE",
            "./addons/custom:/mnt/extra-addons:ro",
        ):
            self.assertIn(expected, compose)
        self.assertNotIn("5432:", compose)
        self.assertIn("secrets: [odoo_db]", compose)

        # Inventory and check recognize Docker workspace.
        listing = self.invoke("workspace", "list", "--home", self.home)
        self.assertEqual(len(listing["projects"]), 1)
        self.assertEqual(listing["projects"][0]["mode"], "docker")
        self.assertEqual(self.invoke("workspace", "check", root)["status"], "checked")

        # Adding an OCA repo requires workspace refresh and updates compose mounts read-only.
        addon(root / "addons/oca/reporting", "report_xlsx", "18.0.1.0.0")
        self.invoke("workspace", "check", root, status=1)
        refreshed = self.invoke("workspace", "refresh", root)
        self.assertEqual(refreshed["status"], "refreshed")
        updated_compose = (root / "compose.yaml").read_text(encoding="utf-8")
        self.assertIn("./addons/oca/reporting:/mnt/extra-addons-1:ro", updated_compose)
        self.assertIn("--addons-path=", updated_compose)

    def test_docker_windows_powershell_generation(self):
        with patch.object(workspace, "WINDOWS", True):
            created = self.init_docker(name="clinica", version=19)
            root = Path(created["root"])
            launcher = root / "odoo-local.ps1"
            self.assertTrue(launcher.is_file())
            self.assertFalse((root / "odoo-local").exists())
            ps_text = launcher.read_text(encoding="utf-8")
            self.assertIn("ValidateSet('start','init','stop','logs','test')", ps_text)
            self.assertIn("^[a-z][a-z0-9_]*$", ps_text)
            readme = (root / "README.md").read_text(encoding="utf-8")
            self.assertIn("./odoo-local.ps1 init", readme)
            self.assertEqual(self.invoke("workspace", "check", root)["status"], "checked")

    def test_docker_adversarial_strix_controls(self):
        # Reject injection, path traversal, privileged ports, and conflicting flags.
        for bad_name in ("../escape", "tienda;id", "tienda$(whoami)", "Tienda"):
            self.init_docker(name=bad_name, status=1)
        for bad_args in (
            ("--port", 80),
            ("--pg-host", "prod.example.com"),
            ("--community-only",),
            ("--source", str(self.root)),
        ):
            self.init_docker(*bad_args, status=1)
        self.assertFalse(self.home.exists())

        # Symlink attack on secret file and tampered launcher must fail closed.
        root = Path(self.init_docker(name="seguro", version=19)["root"])
        outside = self.root / "outside_secret"
        outside.write_text("stolen\n", encoding="utf-8")
        (root / ".secrets/odoo_db").unlink()
        (root / ".secrets/odoo_db").symlink_to(outside)
        self.invoke("workspace", "check", root, status=1)

        # Restore secret, then tamper with launcher.
        (root / ".secrets/odoo_db").unlink()
        (root / ".secrets/odoo_db").write_text("0" * 48 + "\n", encoding="utf-8")
        self.assertEqual(self.invoke("workspace", "check", root)["status"], "checked")
        launcher = root / "odoo-local"
        launcher.write_text(launcher.read_text(encoding="utf-8") + "\nid\n", encoding="utf-8")
        self.invoke("workspace", "check", root, status=1)

        # Dev Compose config must never pass strict production audit-compose policy.
        dev_rendered = {
            "services": {
                "odoo": {
                    "image": "odoo:19.0", "user": "odoo", "read_only": True,
                    "cap_drop": ["ALL"], "security_opt": ["no-new-privileges:true"],
                    "environment": {"PASSWORD_FILE": "/run/secrets/odoo_db"},
                    "ports": [{"host_ip": "127.0.0.1", "target": 8069}],
                    "volumes": [{"type": "bind", "source": "./addons/custom", "read_only": True}],
                },
                "db": {"image": "postgres:17-alpine", "security_opt": ["no-new-privileges:true"]},
            }
        }
        audit = deployment.check_compose(dev_rendered, "registry.example.org/erp@sha256:" + "a" * 64, "odoo", "linux/amd64")
        self.assertFalse(audit["ok"])
        self.assertIn("odoo.image_digest", audit["findings"])
        self.assertIn("odoo.host_mount", audit["findings"])

    def test_wizard_offers_docker_when_no_local_sources(self):
        stream = io.StringIO()
        with patch("sys.stdin.isatty", return_value=True), redirect_stdout(stream):
            with patch("builtins.input", side_effect=["s", "18", "novato", str(self.home), "s"]):
                cli.main(["workspace"])
        out = stream.getvalue()
        self.assertIn("Docker Compose", out)
        self.assertTrue((self.home / "novato-18.0/compose.yaml").is_file())

    def test_in_place_init_dot_and_here_with_git_check_refresh_and_sibling_ports(self):
        original_cwd = Path.cwd()
        self.addCleanup(os.chdir, original_cwd)

        first_dir = self.home / "mi-tienda"
        (first_dir / ".git").mkdir(parents=True)
        os.chdir(first_dir)

        preview = self.invoke("workspace", "init", ".", "-v", 19, "--docker", "--preview")
        self.assertEqual(preview["status"], "preview")
        self.assertEqual(preview["root"], str(first_dir))
        self.assertEqual(preview["settings"]["name"], "mi_tienda")
        self.assertTrue(preview["settings"]["in_place"])
        self.assertFalse((first_dir / "compose.yaml").exists())

        created = self.invoke("workspace", "init", ".", "-v", 19, "--docker")
        self.assertEqual(created["status"], "created")
        self.assertEqual(created["root"], str(first_dir))
        self.assertTrue((first_dir / "compose.yaml").is_file())
        self.assertFalse((first_dir / "mi_tienda-19.0").exists())
        self.assertEqual(self.invoke("workspace", "check", ".")["status"], "checked")

        # Refresh works in-place after adding an OCA repo.
        addon(first_dir / "addons/oca/reporting", "report_xlsx", "19.0.1.0.0")
        self.invoke("workspace", "check", ".", status=1)
        refreshed = self.invoke("workspace", "refresh", ".")
        self.assertEqual(refreshed["status"], "refreshed")
        self.assertIn("./addons/oca/reporting:/mnt/extra-addons-1:ro",
                      (first_dir / "compose.yaml").read_text(encoding="utf-8"))

        # Sibling in-place workspace using --here and --name avoids port collision.
        second_dir = self.home / "19_proyecto"
        second_dir.mkdir(parents=True)
        os.chdir(second_dir)
        self.invoke("workspace", "init", "--here", "-v", 19, "--docker", status=1)
        second = self.invoke("workspace", "init", "--here", "--name", "proyecto_19", "-v", 19, "--docker")
        self.assertEqual(second["root"], str(second_dir))
        self.assertEqual(second["settings"]["name"], "proyecto_19")
        self.assertEqual(second["settings"]["port"], 19070)

        listing = self.invoke("workspace", "list", "--home", self.home)
        self.assertEqual({p["name"] for p in listing["projects"]}, {"mi_tienda", "proyecto_19"})

    def test_in_place_rejects_non_empty_symlinks_and_conflicting_flags(self):
        original_cwd = Path.cwd()
        self.addCleanup(os.chdir, original_cwd)

        dirty = self.home / "ocupada"
        dirty.mkdir(parents=True)
        note = dirty / "notas.txt"
        note.write_text("no tocar\n", encoding="utf-8")
        os.chdir(dirty)

        err = self.invoke("workspace", "init", ".", "-v", 19, "--docker", status=1)
        self.assertIn("no está vacía", err["error"])
        self.assertEqual(note.read_text(encoding="utf-8"), "no tocar\n")
        self.assertFalse((dirty / "compose.yaml").exists())

        empty = self.home / "limpia"
        empty.mkdir(parents=True)
        os.chdir(empty)
        self.invoke("workspace", "init", ".", "-v", 19, "--docker", "--home", self.home, status=1)
        self.invoke("workspace", "init", "-v", 19, "--docker", status=1)
        self.invoke("workspace", "init", "tienda", "--name", "otra", "-v", 19, "--docker", status=1)

        link_dir = self.home / "enlace"
        link_dir.symlink_to(empty)
        with self.assertRaises(ValueError):
            workspace.plan("tienda", 19, docker=True, in_place=True, target_dir=link_dir)

    def test_wizard_supports_in_place_dot_option(self):
        original_cwd = Path.cwd()
        self.addCleanup(os.chdir, original_cwd)
        target = self.home / "aqui_mismo"
        target.mkdir(parents=True)
        os.chdir(target)
        stream = io.StringIO()
        with patch("sys.stdin.isatty", return_value=True), redirect_stdout(stream):
            with patch("builtins.input", side_effect=["s", "19", "aqui_mismo", ".", "s"]):
                cli.main(["workspace"])
        self.assertTrue((target / "compose.yaml").is_file())
        self.assertTrue(json.loads((target / ".odoo-dev.json").read_text(encoding="utf-8"))["in_place"])


if __name__ == "__main__":
    unittest.main()
