"""Unit and adversarial (Strix-style) tests for local maintenance workflows (odoo-dev maintain)."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from test_workspace import addon
from odoo_dev import cli, maintain


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


class MaintainTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / "proyectos"
        env = patch.dict(os.environ, {
            "HOME": str(self.root),
            "NO_COLOR": "1",
            "ODOO_DEV_SOURCES": str(self.root / "sources.json"),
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

    @unittest.skipUnless(shutil.which("git"), "Git required")
    def test_selective_git_upgrade_preview_for_docker_workspace(self):
        ws = json.loads(self.invoke(
            "workspace", "init", "tienda", "-v", "19", "--docker", "--home", self.home, "--json"
        )[0])
        root = Path(ws["root"])
        addon(root / "addons/custom", "mod_a", "19.0.1.0.0")
        addon(root / "addons/custom", "mod_b", "19.0.1.0.0")
        _git(root, "init")
        _git(root, "add", "addons/custom")
        _git(root, "-c", "user.email=ci@example.invalid", "-c", "user.name=CI", "commit", "-m", "base")

        # No changes -> up_to_date.
        clean = json.loads(self.invoke("maintain", "upgrade", root, "--json")[0])
        self.assertEqual(clean["status"], "up_to_date")
        self.assertEqual(clean["addons"], [])

        # Modify only mod_b -> preview proposes -u mod_b only.
        (root / "addons/custom/mod_b/__init__.py").write_text("# modified\n", encoding="utf-8")
        preview = json.loads(self.invoke("maintain", "upgrade", root, "--json")[0])
        self.assertEqual(preview["status"], "preview")
        self.assertFalse(preview["executed"])
        self.assertEqual(preview["addons"], ["mod_b"])
        self.assertIn("-u", preview["command"])
        self.assertIn("mod_b", preview["command"])
        self.assertEqual(preview["command"][:2], ["docker", "compose"])

        # --dry-run never executes even when --run is passed.
        with patch.object(maintain, "_exec_cmd", side_effect=AssertionError("Unexpected execution")):
            prev_dry = json.loads(self.invoke(
                "maintain", "upgrade", root, "--addons", "mod_a,mod_b", "--run", "--dry-run", "--json"
            )[0])
            self.assertEqual(prev_dry["status"], "preview")
            self.assertFalse(prev_dry["executed"])

    def test_i18n_audit_detects_untranslated_fuzzy_duplicates_and_missing_lang(self):
        addons_dir = self.root / "addons"
        addon(addons_dir, "ventas_ext", "19.0.1.0.0")
        i18n = addons_dir / "ventas_ext/i18n"
        i18n.mkdir()
        (i18n / "es.po").write_text(
            'msgid ""\nmsgstr ""\n\n'
            'msgid "Invoice"\nmsgstr "Factura"\n\n'
            'msgid "Pending"\nmsgstr ""\n\n'
            '#, fuzzy\n'
            'msgid "Draft"\nmsgstr "Borrador"\n\n'
            'msgid "Invoice"\nmsgstr "Factura 2"\n',
            encoding="utf-8",
        )
        res = json.loads(self.invoke("maintain", "i18n", addons_dir, "--lang", "fr", "--json", status=1)[0])
        rules = {f["rule"] for f in res["findings"]}
        self.assertFalse(res["ok"])
        self.assertIn("i18n.duplicate_msgid", rules)
        self.assertIn("i18n.untranslated", rules)
        self.assertIn("i18n.fuzzy", rules)
        self.assertIn("i18n.missing_lang", rules)

        # Clean PO passes strict with zero findings.
        (i18n / "es.po").write_text('msgid ""\nmsgstr ""\n\nmsgid "Invoice"\nmsgstr "Factura"\n', encoding="utf-8")
        ok = json.loads(self.invoke("maintain", "i18n", addons_dir, "--lang", "es", "--strict", "--json")[0])
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["findings"], [])

    def test_coordinated_snapshot_plan_manifest_and_tamper_verification(self):
        ws = json.loads(self.invoke(
            "workspace", "init", "clinica", "-v", "18", "--docker", "--home", self.home, "--json"
        )[0])
        root = Path(ws["root"])

        plan = json.loads(self.invoke("maintain", "snapshot", root, "--json")[0])
        self.assertEqual(plan["status"], "preview")
        self.assertEqual(len(plan["steps"]), 2)
        self.assertIn("pg_dump", plan["steps"][0])
        self.assertIn("tar", plan["steps"][1])

        # Create a synthetic complete snapshot (DB + filestore) and write SHA-256 manifest.
        snap = root / "backups/snap1"
        snap.mkdir(parents=True)
        (snap / "clinica_18_dev.dump").write_bytes(b"PGDMP-synthetic")
        (snap / "clinica_18_dev-filestore.tar.gz").write_bytes(b"TARGZ-synthetic")
        maintain.write_snapshot_manifest(snap, database="clinica_18_dev", series="18.0")

        verified = json.loads(self.invoke("maintain", "snapshot", "--verify", snap, "--json")[0])
        self.assertTrue(verified["ok"])
        self.assertEqual(verified["verified_files"], 2)

        # Tampering with dump must fail checksum verification.
        (snap / "clinica_18_dev.dump").write_bytes(b"CORRUPTED")
        tampered = json.loads(self.invoke("maintain", "snapshot", "--verify", snap, "--json", status=1)[0])
        self.assertFalse(tampered["ok"])
        self.assertIn("snapshot.checksum", [f["rule"] for f in tampered["findings"]])

        # DB-only snapshot (missing filestore) must fail incomplete_pair check.
        snap_incomplete = root / "backups/snap_only_db"
        snap_incomplete.mkdir(parents=True)
        (snap_incomplete / "clinica_18_dev.dump").write_bytes(b"PGDMP-only")
        maintain.write_snapshot_manifest(snap_incomplete, database="clinica_18_dev", series="18.0")
        incomplete = json.loads(self.invoke("maintain", "snapshot", "--verify", snap_incomplete, "--json", status=1)[0])
        self.assertIn("snapshot.incomplete_pair", [f["rule"] for f in incomplete["findings"]])

    def test_adversarial_strix_blocks_remote_pg_injection_and_symlinks(self):
        # Reject remote PostgreSQL in workspace marker.
        bad_ws = self.root / "remote_ws"
        bad_ws.mkdir()
        (bad_ws / ".odoo-dev.json").write_text(json.dumps({
            "mode": "local", "name": "prod", "series": "19.0", "database": "prod_db",
            "pg_host": "db.prod.example.com", "pg_port": 5432,
        }), encoding="utf-8")
        self.invoke("maintain", "upgrade", bad_ws, "--addons", "base", "--json", status=1)
        self.invoke("maintain", "snapshot", bad_ws, "--json", status=1)

        # Reject flag injection in --base, bad addon names, bad lang codes, and symlinked snapshot files.
        ws = json.loads(self.invoke(
            "workspace", "init", "seguro", "-v", "19", "--docker", "--home", self.home, "--json"
        )[0])
        root = Path(ws["root"])
        self.invoke("maintain", "upgrade", root, "--base=--upload-pack=evil", "--json", status=1)
        with self.assertRaises(ValueError):
            maintain._changed_addons(root, "--upload-pack=evil")
        self.invoke("maintain", "upgrade", root, "--addons", "base;id", "--json", status=1)
        self.invoke("maintain", "i18n", root, "--lang", "../../etc/passwd", "--json", status=1)

        snap = root / "backups/sym_snap"
        snap.mkdir(parents=True)
        outside = self.root / "outside.dump"
        outside.write_bytes(b"outside")
        (snap / "seguro_19_dev.dump").symlink_to(outside)
        (snap / "snapshot-manifest.json").write_text(json.dumps({
            "schema": 1, "database": "seguro_19_dev", "series": "19.0",
            "files": {"seguro_19_dev.dump": "0" * 64, "../escape": "0" * 64},
        }), encoding="utf-8")
        bad_snap = json.loads(self.invoke("maintain", "snapshot", "--verify", snap, "--json", status=1)[0])
        rules = {f["rule"] for f in bad_snap["findings"]}
        self.assertIn("snapshot.missing", rules)
        self.assertIn("snapshot.path", rules)


if __name__ == "__main__":
    unittest.main()
