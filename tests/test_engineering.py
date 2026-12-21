import json
import unittest

from odoo_dev.engineering import engineering_plan
from odoo_dev.workflows import workflow


class EngineeringPlanTests(unittest.TestCase):
    def test_each_flow_preserves_step_order_and_is_deterministic(self):
        for kind in ("feature", "fix", "report", "bigdata", "migration", "release"):
            with self.subTest(kind=kind):
                flow = workflow(task="cambio", choice=kind)
                plan = engineering_plan("cambio", "18.0", flow)
                self.assertEqual(plan, engineering_plan("cambio", "18.0", flow))
                json.dumps(plan, sort_keys=True, ensure_ascii=False)
                self.assertEqual(flow["steps"], [s["etapa"] for s in plan["etapas"]])
                self.assertIn("no autoriza producción", plan["politica"])

    def test_specialized_acceptance_and_custom_missing_controls(self):
        flow = workflow(task="", choice="feature", steps="inspect,design,implement")
        plan = engineering_plan("adjuntos S3, migración entre versiones, reporte PDF, volumen", "17.0", flow, 2500)
        self.assertEqual(flow["steps"], [s["etapa"] for s in plan["etapas"]])
        impl = next(s for s in plan["etapas"] if s["etapa"] == "implement")
        self.assertIn("prueba que falle", impl["aceptacion"])
        self.assertEqual(set(plan["pendiente"]), {"sources", "test", "risk", "gate", "compare", "render", "measure", "impact", "security", "recovery"})
        self.assertIn("no autoriza producción", plan["politica"])

    def test_storage_report_bigdata_and_migration_details(self):
        cases = [("migration", "migración", 0, "compare"),
                 ("report", "reporte PDF", 0, "render"),
                 ("bigdata", "procesamiento", 900, "measure"),
                 ("feature", "adjuntos S3", 0, "risk")]
        for kind, task, count, key in cases:
            with self.subTest(kind=kind):
                flow = workflow(task=task, choice=kind)
                plan = engineering_plan(task, "18.0", flow, count)
                self.assertEqual(flow["steps"], [s["etapa"] for s in plan["etapas"]])
                self.assertNotIn(key, plan["pendiente"])

    def test_rejects_negative_count(self):
        with self.assertRaises(ValueError):
            engineering_plan("x", "18", workflow(task="x"), -1)

    def test_skill_selection_by_stage_and_area(self):
        from odoo_dev import api
        from odoo_dev.engineering import STAGE_SKILLS
        from odoo_dev.improvements import SKILLS
        from odoo_dev.obsidian_report import _RECOMMENDATIONS
        self.assertEqual(set(SKILLS), set(_RECOMMENDATIONS))
        self.assertTrue(set(SKILLS.values()) | set(STAGE_SKILLS.values()) <= dict(api._all_skills()).keys())
        for task, step, skill in (
            ("vista OWL", "design", "odoo_user_experience"),
            ("vista OWL", "implement", "odoo_owl_frontend"),
            ("reporte XLSX", "render", "odoo_xlsx_reports"),
            ("ClickHouse", "measure", "odoo_analytics_pipeline"),
        ):
            plan = engineering_plan(task, "19", workflow(task=task))
            actual = {s["etapa"]: s["skill"] for s in plan["etapas"]}
            self.assertEqual(actual[step].split("/")[-1], skill)


if __name__ == "__main__":
    unittest.main()
