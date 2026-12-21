import tempfile
import unittest
from pathlib import Path

from odoo_dev.obsidian_report import publish_note


class ObsidianReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.vault = Path(self.tmp.name) / "vault"
        (self.vault / ".obsidian").mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_privacy_and_deduplication(self):
        report = {"series": "18.0", "risk": "critical", "coverage": {"addons": 1, "with_tests": 0, "runtime": "not-run"}, "actions": [{"code": "security", "priority": "P0", "title": "SECRET", "detail": "/private/path"}], "security": {"errors": 2, "warnings": 1}, "graph": {"nodes": 4, "edges": 3}}
        first = publish_note(self.vault, report)
        self.assertTrue(first["created"])
        body = (self.vault / first["note"]).read_text()
        self.assertNotIn("SECRET", body)
        self.assertNotIn("/private/path", body)
        self.assertIn("ir.model.access", body)
        self.assertFalse(publish_note(self.vault, report)["created"])

    def test_requires_obsidian_and_rejects_symlink(self):
        with self.assertRaises(ValueError): publish_note(Path(self.tmp.name), {})
        target = self.vault / publish_note(self.vault, {"series": "18.0"})["note"]
        target.unlink()
        target.symlink_to("missing")
        with self.assertRaises(ValueError): publish_note(self.vault, {"series": "18.0"})


if __name__ == "__main__": unittest.main()
