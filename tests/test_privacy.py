"""Do not include real credential examples or identifying paths in fixtures."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("privacy", Path(__file__).resolve().parents[1] / "scripts/privacy.py")
privacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(privacy)


class PrivacyTests(unittest.TestCase):
    def test_block_obsidian_source_and_raw_note(self):
        for name in ("docs/learning-sources.json", "notes/.obsidian/config.json"):
            self.assertEqual(privacy.reason(name, b"{}"), "private file")
        self.assertEqual(privacy.reason("docs/example.md", b"---\r\ntype: error\r\n---\r\n"), "private error note")

    def test_private_notes_and_machine_files_are_blocked_at_any_depth(self):
        for name in ("docs/project-notes/note.md", "one/.odoo-dev-local/file.png",
                     "skills/domain/area/references/case-18-demo.json", "src/.env.local",
                     "package/keys/client.p12", "test/pgdata/file", "bundle/odoo.conf"):
            with self.subTest(name=name):
                self.assertEqual(privacy.reason(name, b""), "private file")
        self.assertIsNone(privacy.reason("skills/domain/area/references/case-example.md", b"synthetic"))

    def test_blocked_content_is_never_printed(self):
        for value in (b"/" + b"Users/" + b"persona/project", b"db:" + b"//example:placeholder" + b"@example.invalid",
                      b"-----BEGIN " + b"PRIVATE KEY-----"):
            with self.assertRaises(SystemExit) as err:
                privacy.check([("note.md", value)], patterns_only=True)
            self.assertNotIn(value.decode(), str(err.exception))

    def test_staged_content_checked_even_when_working_tree_is_clean(self):
        def git(*args):
            if args[0] == "ls-files":
                return b""
            if args[0] == "diff":
                return b"demo.md\0"
            self.assertEqual(args, ("show", ":demo.md"))
            return b"/" + b"home/" + b"persona/project"

        with patch.object(privacy, "git", git), self.assertRaises(SystemExit):
            privacy.check(privacy.candidates(), patterns_only=True)
