"""Exercise the CLI contract with synthetic addons, no server, Docker or live assistant."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
import shlex
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from toon_format import decode

from impact_demo import example
from test_delivery import source, write
from test_deployment_security import ARGS, project
from test_workspace import addon
from odoo_dev import cli, skill_install
from odoo_dev.agent_output import decision
from odoo_dev.cli_help import EXAMPLES, children


class AgentCLI(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        env = patch.dict(os.environ, {"HOME": str(self.root), "NO_COLOR": "1",
                                      "ODOO_DEV_SOURCES": str(self.root / "registry.json")})
        env.start()
        self.addCleanup(env.stop)
        self.before, self.after, self.code = [self.root / name for name in ("before", "after", "code")]
        example(self.before)
        example(self.after, "x_delivery_code")
        source(self.code, 19)
        self.compare = [self.after, "--before", self.before, "--source", self.code, "-v", "19"]

    def invoke(self, *args, status=0, stdin="", diagnostic=False):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stderr(err), redirect_stdout(out), patch("sys.stdin", io.StringIO(stdin)):
            try:
                cli.main(list(map(str, args)))
            except SystemExit as exc:
                self.assertEqual(exc.code, status, (err.getvalue() + out.getvalue())[:300])
            else:
                self.assertEqual(status, 0, out.getvalue()[:300])
        self.assertNotIn("\033", out.getvalue() + err.getvalue())
        if diagnostic:
            self.assertFalse(out.getvalue())
            return err.getvalue()
        self.assertFalse(err.getvalue(), err.getvalue())
        return out.getvalue()

    def machine(self, *args, fmt="compact", **opts):
        text = self.invoke(*args, "--format", fmt, **opts)
        return decode(text) if fmt == "toon" else json.loads(text)

    def test_full_json_contracts_and_nested_options(self):
        args = ["plan", "Reporte contable", "-v", "19", "--full"]
        self.assertEqual(self.invoke(*args, "--format", "json"), self.invoke(*args, "--json"))
        self.assertEqual(self.invoke("learn", "--format", "compact", "status"),
                         self.invoke("learn", "status", "--format=compact"))
        self.invoke("learn", "--json", "status", "--format", "human", status=2)
        self.assertIn("Odoo Dev", self.invoke("workspace", "init", "--version"))
        self.assertIn("Odoo Dev", self.invoke("analyze", "--version"))
        self.assertIn("O D O O", self.invoke("plan", "Prueba", "--format", "human"))
        self.assertIn("No se completó", self.invoke("plan", "Prueba", "-v", "10",
                      "--format", "human", status=1, diagnostic=True))

    def test_decisions_are_equivalent_and_never_autorun(self):
        parser = cli.parser()
        for args, status in [
            (["plan", "Reporte contable con ClickHouse", "-v", "19", "--record-count", "1000000"], 0),
            (["design", "Cobranza", "-v", "18"], 0),
            (["debug", "Error de acceso al imprimir", "-v", "19"], 0),
            (["analyze", *self.compare], 1),
            (["gate", *self.compare], 1),
            (["inspect", self.after], 0),
            (["verify", "--model", "res.partner", "--addon", "base", "--field", "missing_test_field",
              "--source", self.code, "-v", "19"], 1),
            (["gate", "-v", "19", "--unknown", "PRIVATE_CANARY"], 2),
        ]:
            with self.subTest(command=args[0]):
                data = self.machine(*args, status=status)
                self.assertEqual(data, self.machine(*args, fmt="toon", status=status))
                self.assertNotIn("PRIVATE_CANARY", str(data))
                self.assertEqual(data["ok"], status == 0)
                for program, *arguments in data["next_actions"]:
                    self.assertEqual(program, "odoo-dev")
                    self.assertIn(arguments[0], {"read", "help", "sources"})
                    self.assertIn(arguments[0], children(parser))
                    parser.parse_args(arguments)
                    self.assertFalse(set(arguments) & {"--run", "--register", "--context7", "--save"})
                    self.invoke(*arguments)

    def test_blocker_priority_and_omissions_are_explicit(self):
        full = self.invoke("analyze", *self.compare, "--json", status=1)
        summary = self.invoke("analyze", *self.compare, "--format", "compact", status=1)
        self.assertLess(len(summary), len(full) // 2)
        data = json.loads(summary)
        self.assertEqual(data["references"][0]["file"], "route_report/report.xml")
        self.assertEqual(data["reports"], ["route_report"])
        self.assertEqual(data["release_status"], "blocked")
        self.assertIn("tests_pending", data["stop_reasons"])
        self.assertIn("risk_review", data["stop_reasons"])
        self.assertEqual(data["actions"][0]["priority"], "P0")
        self.assertNotIn(str(self.root), summary)
        review = decision("review", {"findings": [{"severity": "warning"}] * 12 +
                                     [{"severity": "error", "rule": "critical"}]}, failed=True)
        self.assertEqual(review["findings"][0]["rule"], "critical")
        self.assertEqual(review["omitted"], {"findings": 8})
        self.assertIn("read_full_json", review["stop_reasons"])

    def test_every_help_example_round_trips_with_fake_inputs(self):
        # Run from a detached folder. Never use an example's relative path in the checkout.
        original = Path.cwd()
        self.addCleanup(os.chdir, original)
        os.chdir(self.root)
        replacements = {"./addons": "after", "./anterior": "before", "./mi_modulo": "after/route_base",
                        "./fuentes": "code", "./casos": "before", "./notas": "before"}
        for command, parser in children(cli.parser()).items():
            if command == "scaffold-addon":
                continue
            for topic in [command, *(command + " " + sub for sub in children(parser))]:
                with self.subTest(topic=topic):
                    raw = shlex.split(EXAMPLES.get(topic, topic).partition(" < ")[0])
                    args = [replacements.get(a, a) for a in raw if a != "--json"]
                    if command in ("analyze", "verify", "gate", "preflight"):
                        args.extend(["--source", "code"])
                    stdin = ""
                    if command == "audit-compose":
                        args, stdin = ["audit-compose", *ARGS], json.dumps(project())
                    values = []
                    for fmt in ("compact", "toon"):
                        output = io.StringIO()
                        with redirect_stdout(output), patch("sys.stdin", io.StringIO(stdin)):
                            try:
                                cli.main([*args, "--dry-run", "--format", fmt])
                                code = 0
                            except SystemExit as exc:
                                code = exc.code
                        self.assertIn(code, (0, 1))
                        value = (decode if fmt == "toon" else json.loads)(output.getvalue())
                        values.append((code, value))
                    self.assertEqual(*values)

    def test_missing_context_and_compose(self):
        data = self.machine("plan", "Falla de permisos")
        self.assertIn("confirm_series", data["stop_reasons"])
        self.assertNotIn("series", data)
        self.assertEqual(self.machine("audit-compose", *ARGS, stdin=json.dumps(project()))["ok"], True)
        self.assertFalse(self.machine("audit-compose", *ARGS, stdin="broken", status=2)["ok"])
        self.assertTrue(self.machine("debug", "ClickHouse", "-v", "19")["case_checks"][0]["different_series"])

    def test_no_input_does_not_launch_wizards(self):
        with patch("builtins.input", side_effect=AssertionError("Unexpected prompt")), \
                patch("sys.stdin.isatty", return_value=True), patch("sys.stdout.isatty", return_value=True), \
                redirect_stdout(io.StringIO()):
            for command in ("setup", "menu", "workspace"):
                for flags in (["--no-input"], ["--dry-run"], ["--format", "toon"]):
                    cli.main([command, *flags])

    def test_preview_never_mutates_or_calls_external_adapters(self):
        dest = self.root / "new"
        write(self.code, "requirements.txt", "")
        write(self.code, "odoo/__main__.py", "")
        addon(self.code / "odoo/addons", "web", "1.0")
        write(self.code, "odoo/addons/test_data_module/__manifest__.py", "{}")
        with patch("odoo_dev.context_docs.documentation", side_effect=AssertionError("Network request")), \
                patch("odoo_dev.onboarding.prepare_lab", side_effect=AssertionError("Unexpected prompt")), \
                patch("odoo_dev.learning._save", side_effect=AssertionError("Unexpected write")):
            for args in (
                ["scaffold-addon", dest, "-v", 19], ["guard", dest, "-v", 19],
                ["sources", self.code, "--register"], ["workflow", "Ventas", "--save", dest],
                ["wiki", "new", dest, "--id", "demo", "--title", "Prueba", "-v", 19],
                ["learn", "enable", self.before, "-v", 19], ["learn", "disable", "-v", 19],
                ["workspace", "init", "demo", "-v", 19, "--home", dest, "--source", self.code],
                ["graph", "build", self.after, "-v", 19, "--output", dest, "--graphify"],
                ["verify", self.after, "-v", 19, "--source", self.code, "--context7"],
                ["test", self.after / "route_base", "-v", 19, "--run"],
                ["impact", self.after, "--before", self.before, "-v", 19, "--run"],
                ["analyze", *self.compare, "--context7", "--obsidian", dest, "--dashboard", dest],
                ["gate", *self.compare, "--receipt-dir", dest],
            ):
                with self.subTest(command=args[0]):
                    data = self.machine(*args, "--dry-run", status=int(args[0] in ("gate", "analyze")))
                    self.assertTrue(data["dry_run"])
                    self.assertIn("preview_only", data["stop_reasons"])
                    if "--run" in args:
                        self.assertEqual(data["runtime_validation"], "not-run")
                    self.assertFalse(dest.exists())
                    self.assertFalse((self.root / "registry.json").exists())

    @patch.dict(os.environ, ODOO_WORKBENCH_ROLE="maintainer")
    def test_client_install_update_and_foreign_files(self):
        for agent in skill_install.AGENTS:
            work = self.root / agent
            work.mkdir()
            with self.subTest(agent=agent), patch("pathlib.Path.cwd", return_value=work):
                flags = ["install", "--skills", "--agent", agent, "--local"]
                target = Path(self.machine(*flags, "--dry-run")["path"])
                self.assertFalse(target.parent.exists())
                self.assertTrue(target.is_relative_to(work))
                self.assertEqual(self.machine(*flags)["status"], "installed")
                self.assertEqual(self.machine(*flags)["status"], "current")
                self.assertTrue(target.read_bytes().startswith(skill_install.BUNDLED.read_bytes()))
                self.assertNotIn(str(work), target.read_text())
                self.assertEqual(list(target.parent.iterdir()), [target])
                target.write_bytes(skill_install._managed(b"previous"))
                self.machine(*flags, status=1)
                self.assertEqual(self.machine(*flags, "--update", "--dry-run")["status"], "would_update")
                self.assertEqual(target.read_bytes(), skill_install._managed(b"previous"))
                self.assertEqual(self.machine(*flags, "--update")["status"], "updated")
                target.write_text("custom")
                self.machine(*flags, "--update", status=1)
                self.assertEqual(target.read_text(), "custom")

    def test_linked_skill_and_unrelated_symlinks(self):
        flags = ["install", "--skills", "--agent", "kiro", "--update"]
        folder = self.root / ".kiro/skills/odoo-dev"
        folder.parent.mkdir(parents=True)
        folder.symlink_to(self.after, target_is_directory=True)
        self.machine(*flags, status=1)
        self.assertFalse((self.after / "SKILL.md").exists())
        folder.unlink()
        folder.symlink_to(skill_install.BUNDLED.parent, target_is_directory=True)
        self.assertEqual(self.machine(*flags)["status"], "linked")
