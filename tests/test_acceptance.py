import unittest

from odoo_dev.acceptance import acceptance_cases


class AcceptanceCasesTest(unittest.TestCase):
    def test_prioritized_cases_from_findings(self):
        result = {"findings": [{"area": x} for x in ("filestore", "security", "volume", "database")],
                  "unresolved": [{"addon": "sales", "model": "sale.order", "name": "amount_total"}],
                  "previous_series": "17.0", "reports": {"sale": ["sale/report.xml"]}, "references": [{"consumer": "invoice"}], "ui_files": ["views.xml"]}
        cases = acceptance_cases(result)
        self.assertEqual([c["id"] for c in cases], [
            "filestore-restore", "migration", "volume-bound", "permissions", "pending-references",
            "consumer-reports", "contract-consumers", "user-flow",
        ])
        self.assertTrue(all(c["status"] == "pending" for c in cases))

    def test_dependencies_are_not_report_files(self):
        result = {"impact_chains": {"producer": ["producer"], "subscriber": ["producer", "subscriber"]},
                  "required_evidence": ["load", "permissions"]}
        checks = {case["id"]: case["action"] for case in acceptance_cases(result)}
        self.assertIn("subscriber", checks["contract-consumers"])
        self.assertNotIn("consumer-reports", checks)
        self.assertIn("volume-bound", checks)
        self.assertIn("permissions", checks)

    def test_empty_and_input_is_untouched(self):
        result = {"findings": [], "references": []}
        snapshot = dict(result)
        self.assertEqual(acceptance_cases(result), [])
        self.assertEqual(result, snapshot)

    def test_bounded_and_reference_cases(self):
        result = {"references": [{"symbol": f"model.field{i}"} for i in range(12)]}
        cases = acceptance_cases(result)
        self.assertLessEqual(len(cases), 8)
        self.assertEqual(cases[0]["id"], "contract-consumers")
        self.assertIn("model.field0", cases[0]["action"])


if __name__ == "__main__":
    unittest.main()
