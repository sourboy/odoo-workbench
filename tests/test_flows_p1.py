import json
import tempfile
import unittest
from pathlib import Path

from odoo_dev import cli
from odoo_dev.workflows import recommend, workflow


class WorkflowRoutingP1(unittest.TestCase):
    def plan(self, task, version, *options):
        args = cli.parser().parse_args(["plan", task, "-v", version, "--json", *options])
        return cli.execute(args)

    def test_six_flows_compact_and_full(self):
        examples = {"feature": "Crear ficha de producto", "fix": "Corregir corrupción de datos",
                    "bigdata": "MemoryError al contabilizar secuencias dispersas",
                    "report": "Informe de cobranza", "migration": "Migrar informe ClickHouse con OOM",
                    "release": "Preparar despliegue"}
        for version in ("17", "18", "19"):
            for name, task in examples.items():
                with self.subTest(version=version, task=task):
                    brief = self.plan(task, version)
                    full = self.plan(task, version, "--full")
                    self.assertEqual(brief["version"], version + ".0")
                    self.assertEqual(brief["workflow"]["workflow"], name)
                    for key in ("challenge", "case_checks", "release_status"):
                        self.assertEqual(brief[key], full[key])
                    self.assertEqual(brief["workflow"]["steps"], full["workflow"]["steps"])
                    self.assertLess(len(json.dumps(brief)), len(json.dumps(full)))
                    if name == "bigdata":
                        self.assertEqual(brief["case_checks"][0]["different_series"], version != "18")

    def test_bigdata_report_keeps_render_step(self):
        result = workflow(task="informe de ClickHouse")
        self.assertEqual(result["workflow"], "bigdata")
        self.assertIn("render", result["steps"])

    def test_corruption_routes_to_reproduction(self):
        self.assertEqual(recommend("corrupción de datos")[0], "fix")

    def test_oom_and_migration_routing(self):
        self.assertEqual(recommend("OOM al recalcular")[0], "bigdata")
        steps = workflow("MemoryError en un informe de ClickHouse")["steps"]
        self.assertLess(steps.index("reproduce"), steps.index("implement"))
        self.assertIn("render", steps)
        self.assertNotIn("reproduce", workflow("Nuevo informe de ClickHouse")["steps"])
        self.assertEqual(recommend("migrar módulo entre versiones")[0], "migration")

    def test_config_choice_and_steps_are_preferences(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "workflow.json"
            path.write_text(json.dumps({"workflow": "report", "steps": ["inspect", "render"]}))
            result = workflow(task="OOM", config=str(path))
            self.assertEqual(result["recommended"], "bigdata")
            self.assertEqual(result["workflow"], "report")
            self.assertEqual(result["steps"], ["inspect", "render"])
            for version in ("17", "18", "19"):
                plan = self.plan("Informe ClickHouse con OOM", version, "--config", str(path))
                self.assertEqual(plan["workflow"]["steps"], result["steps"])
                self.assertEqual(plan["workflow"]["workflow"], "report")
                self.assertEqual(plan["case_checks"][0]["id"], "ch-fallback")


if __name__ == "__main__":
    unittest.main()
