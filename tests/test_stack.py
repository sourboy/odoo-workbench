"""Unit and adversarial (Strix-style) tests for reproducible stacks (odoo-dev stack)."""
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
from odoo_dev import cli, stack


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)
    return proc.stdout.strip()


class StackTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.project = self.root / "tienda"
        (self.project / "addons/custom").mkdir(parents=True)
        (self.project / "addons/oca").mkdir(parents=True)
        addon(self.project / "addons/custom", "mi_modulo", "19.0.1.0.0")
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
    def test_stack_init_lock_check_and_drift_detection(self):
        oca_repo = self.project / "addons/oca/reporting"
        oca_repo.mkdir(parents=True)
        addon(oca_repo, "report_xlsx", "19.0.1.0.0")
        _git(oca_repo, "init", "-b", "19.0")
        _git(oca_repo, "add", ".")
        _git(oca_repo, "-c", "user.email=ci@example.invalid", "-c", "user.name=CI", "commit", "-m", "init")
        first_sha = _git(oca_repo, "rev-parse", "HEAD")

        # Preview does not write.
        prev = json.loads(self.invoke("stack", "init", self.project, "-v", "19", "--dry-run", "--json")[0])
        self.assertEqual(prev["status"], "would_create")
        self.assertFalse((self.project / stack.STACK_FILE).exists())

        # Init creates odoo-stack.json; second init refuses without --force.
        created = json.loads(self.invoke("stack", "init", self.project, "-v", "19", "--json")[0])
        self.assertEqual(created["status"], "created")
        self.invoke("stack", "init", self.project, "-v", "19", "--json", status=1)

        # Check fails before lockfile exists.
        missing_lock = json.loads(self.invoke("stack", "check", self.project, "--json", status=1)[0])
        self.assertEqual(missing_lock["release_status"], "blocked")
        self.assertIn("stack.lock_missing", [f["rule"] for f in missing_lock["findings"]])

        # Lock records exact 40-char SHA and manifest hashes.
        locked = json.loads(self.invoke("stack", "lock", self.project, "--json")[0])
        self.assertEqual(locked["status"], "locked")
        oca_entry = next(r for r in locked["repositories"] if r["name"] == "reporting")
        self.assertEqual(oca_entry["commit"], first_sha)
        self.assertFalse(oca_entry["dirty"])

        # Clean check succeeds normally, warns on mutable image tag under --strict.
        clean = json.loads(self.invoke("stack", "check", self.project, "--json")[0])
        self.assertTrue(clean["ok"])
        self.assertEqual(clean["release_status"], "requires_project_validation")
        self.invoke("stack", "check", self.project, "--strict", "--json", status=1)

        # Uncommitted edit triggers stack.dirty_repo.
        (oca_repo / "README.txt").write_text("dirty\n", encoding="utf-8")
        dirty = json.loads(self.invoke("stack", "check", self.project, "--json", status=1)[0])
        self.assertIn("stack.dirty_repo", [f["rule"] for f in dirty["findings"]])

        # New commit triggers stack.commit_drift.
        _git(oca_repo, "add", ".")
        _git(oca_repo, "-c", "user.email=ci@example.invalid", "-c", "user.name=CI", "commit", "-m", "second")
        drift = json.loads(self.invoke("stack", "check", self.project, "--json", status=1)[0])
        self.assertIn("stack.commit_drift", [f["rule"] for f in drift["findings"]])

        # Modifying a custom manifest triggers stack.manifest_changed.
        (self.project / "addons/custom/mi_modulo/__manifest__.py").write_text(
            "{'name': 'mi_modulo', 'version': '19.0.1.0.1', 'depends': ['base']}\n", encoding="utf-8"
        )
        changed = json.loads(self.invoke("stack", "check", self.project, "--json", status=1)[0])
        self.assertIn("stack.manifest_changed", [f["rule"] for f in changed["findings"]])

    def test_hardened_dockerfile_and_strict_digest(self):
        self.invoke("stack", "init", self.project, "-v", "19", "--json")

        # Preview generates hardened Dockerfile without writing.
        prev = json.loads(self.invoke("stack", "dockerfile", self.project, "--dry-run", "--json")[0])
        self.assertEqual(prev["status"], "would_create")
        self.assertFalse((self.project / "Dockerfile").exists())
        df = prev["dockerfile"]
        for expected in (
            "FROM odoo:19.0",
            "COPY --chown=odoo:odoo ./addons/custom/ /mnt/extra-addons/custom/",
            "chmod -R a-w /mnt/extra-addons",
            "USER odoo",
            "--no-database-list",
        ):
            self.assertIn(expected, df)
        self.assertNotIn("PASSWORD", df)
        self.assertNotIn("SECRET", df)

        # --strict rejects mutable tag and accepts pinned @sha256 digest.
        self.invoke("stack", "dockerfile", self.project, "--strict", "--dry-run", "--json", status=1)
        pinned = "odoo@sha256:" + "a" * 64
        built = json.loads(self.invoke("stack", "dockerfile", self.project, "--base-image", pinned,
                                       "--strict", "--json")[0])
        self.assertEqual(built["status"], "created")
        self.assertTrue(built["digest_pinned"])
        self.assertTrue((self.project / "Dockerfile").is_file())
        # Refuses overwrite without --force.
        self.invoke("stack", "dockerfile", self.project, "--base-image", pinned, "--json", status=1)

    @unittest.skipUnless(shutil.which("git"), "Git required")
    def test_adversarial_strix_injection_traversal_symlinks_and_branch_mismatch(self):
        # Reject Dockerfile injection in --base-image.
        for bad_img in ("odoo:19.0\nRUN id", "odoo:19.0;id", "odoo:19.0 $(whoami)", "odoo:19.0 --bad"):
            with self.subTest(bad_img=bad_img):
                self.invoke("stack", "init", self.project, "-v", "19", "--base-image", bad_img, "--json", status=1)

        # Reject wrong-series Git branch in OCA repo.
        wrong_oca = self.project / "addons/oca/wrong"
        wrong_oca.mkdir(parents=True)
        addon(wrong_oca, "other_mod", "19.0.1.0.0")
        _git(wrong_oca, "init", "-b", "18.0")
        _git(wrong_oca, "add", ".")
        _git(wrong_oca, "-c", "user.email=ci@example.invalid", "-c", "user.name=CI", "commit", "-m", "wrong branch")
        self.invoke("stack", "init", self.project, "-v", "19", "--json")
        self.invoke("stack", "lock", self.project, "--json", status=1)

        # Reject path traversal inside odoo-stack.json.
        (self.project / stack.STACK_FILE).write_text(json.dumps({
            "schema": 1, "series": "19.0", "base_image": "odoo:19.0",
            "repositories": [{"name": "evil", "kind": "oca", "path": "../../outside", "addons": []}],
        }), encoding="utf-8")
        self.invoke("stack", "check", self.project, "--json", status=1)

        # Reject symlinked odoo-stack.json.
        outside = self.root / "outside.json"
        outside.write_text('{"schema": 1, "series": "19.0", "base_image": "odoo:19.0", "repositories": []}', encoding="utf-8")
        (self.project / stack.STACK_FILE).unlink()
        (self.project / stack.STACK_FILE).symlink_to(outside)
        self.invoke("stack", "check", self.project, "--json", status=1)

        # Reject duplicate addons across custom and oca.
        (self.project / stack.STACK_FILE).unlink()
        dup_repo = self.project / "addons/oca/dup"
        dup_repo.mkdir(parents=True)
        addon(dup_repo, "mi_modulo", "19.0.1.0.0")
        self.invoke("stack", "init", self.project, "-v", "19", "--json", status=1)


if __name__ == "__main__":
    unittest.main()
