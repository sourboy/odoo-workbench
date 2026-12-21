"""Only synthetic, anonymized cases in an isolated folder."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from odoo_dev import api, cli
from odoo_dev.wiki import catalog, new_case


class WikiTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "cases"

    def invoke(self, action, *options, failure=False):
        out = StringIO()
        with redirect_stdout(out):
            try:
                cli.main(["wiki", action, str(self.folder), *options, "--json"])
            except SystemExit as exc:
                self.assertTrue(failure)
                self.assertEqual(exc.code, 1)
            else:
                self.assertFalse(failure)
        return json.loads(out.getvalue())

    def case(self, slug="corte", version="19", status="validated", **fields):
        path = Path(new_case(self.folder, slug, "Conciliación", version)["path"])
        data = json.loads(path.read_text())
        data.update(status=status, source_commit="a" * 40, problem="Importe duplicado", reproduction="Con dos líneas",
                    permissions_and_companies="Rol contable en A", solution="Agrupar por asiento",
                    counterexample="Pago revertido", failing_test="Dos líneas multiplican el total",
                    tests_and_results=["Dos líneas, un saldo"], limitations=["Una moneda"],
                    edition_and_dependencies=["Community", "account"], native_options_considered=["Pivote"],
                    sources=["prueba local"], reviewed_on="2025-10-20")
        data.update(fields)
        path.write_text(json.dumps(data))
        return path

    def test_one_template_no_overwrite_and_no_implicit_promotion(self):
        args = ["--title", "Cobranza", "--id", "cobranza", "-v", "19"]
        record = self.invoke("new", *args)
        path = Path(record["path"])
        expected = json.loads(api.get_case_template("Cobranza", "19"))
        self.assertEqual(json.loads(path.read_text()), expected)
        self.invoke("new", *args, failure=True)
        self.assertEqual(json.loads(path.read_text()), expected)
        self.assertEqual(self.invoke("check")["drafts"], 1)
        self.assertIn("draft", self.invoke("index")["markdown"])
        self.assertEqual(self.invoke("search", "-v", "19", "--query", "cobranza")["results"], [])

    def test_series_exclusions_revision_limit_and_short_output(self):
        self.case(version="18")
        self.case("viejo", status="deprecated")
        for i in range(6):
            self.case(f"caso-{i}")
        args = ("-v", "19", "--query", "conciliacion account")
        result = self.invoke("search", *args)
        self.assertEqual(result["matched"], 6)
        self.assertEqual(len(result["results"]), 5)
        self.assertTrue(all(hit["file"].startswith("case-19-caso-") for hit in result["results"]))
        self.assertNotIn("Importe duplicado", str(result))
        self.assertEqual(self.invoke("search", *args, "--commit", "b" * 40)["matched"], 0)
        self.assertEqual(self.invoke("search", *args, "--commit", "a" * 40)["matched"], 6)
        self.invoke("search", "-v", "19.1", "--query", "x", failure=True)

    def test_links_and_false_evidence_fail_closed(self):
        self.case(related=["case-19-saldo"])
        self.assertFalse(self.invoke("check", failure=True)["ok"])
        path = self.case("saldo")
        self.assertEqual(self.invoke("check")["cases"], 2)
        base = json.loads(path.read_text())
        for invalid in ({"sources": []}, {"tests_and_results": [""]}, {"source_commit": "bad"},
                        {"failing_test": ""}, {"reviewed_on": "2999-12-31"}, {"odoo_version": "17.0"},
                        {"related": ["../case-19-corte"]}, {"related": ["case-19-saldo"]}):
            with self.subTest(invalid=invalid):
                path.write_text(json.dumps({**base, **invalid}))
                self.assertNotIn("results", self.invoke("search", "-v", "19", "--query", "corte", failure=True))

    def test_unsafe_inputs_and_markdown(self):
        self.invoke("new", "--title", "x", "--id", "../outside", "-v", "19", failure=True)
        self.assertFalse(self.folder.exists())
        path = self.case(title="x](https://example.invalid) <img>")
        doc = catalog(self.folder, "index")["markdown"]
        self.assertNotIn("](https", doc)
        self.assertNotIn("<img>", doc)
        other = self.folder / "case-19-enlace.json"
        other.symlink_to(path)
        self.assertFalse(catalog(self.folder, "check")["ok"])
        other.unlink()
        path.write_text("x" * 65537)
        self.assertFalse(catalog(self.folder, "check")["ok"])
        path.write_text("invalid-private-data")
        self.assertNotIn("private-data", str(self.invoke("check", failure=True)))
