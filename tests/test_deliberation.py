import unittest

from odoo_dev.deliberation import deliberation


class DeliberationTests(unittest.TestCase):
    def test_outputs_compact_spanish_tdd_guidance(self):
        result = deliberation('informe de ventas', 'report', 'report', 25000)
        self.assertEqual(set(result), {'question', 'alternative', 'counterexample', 'red', 'green', 'refactor'})
        self.assertIn('prueba', result['red'])
        self.assertIn('permisos', result['counterexample'])
        self.assertLess(len(str(result).encode()), 1024)

    def test_selected_migration_and_normalized_operation(self):
        result = deliberation('actualizar version', 'migration', 'leer', 0)
        self.assertIn('origen y destino', result['question'])
        self.assertIn('Ensayar', result['green'])

    def test_release_never_turns_into_an_implementation(self):
        result = deliberation("Desplegar reporte masivo", "release")
        self.assertIn("evidencia", result["red"])
        self.assertIn("pipeline", result["green"])

    def test_distinct_decisions_mixed_risks_and_no_size_threshold(self):
        tasks = {name: deliberation("extensión", name) for name in
                 ("feature", "fix", "migration", "report", "release", "bigdata")}
        self.assertEqual(len({v["question"] for v in tasks.values()}), 6)
        self.assertIn("memoria", tasks["bigdata"]["green"])
        result = deliberation("Migrar formulario y reporte de millones", "migration")
        self.assertIn("totales", result["red"])
        for step in ("migración", "memoria", "reabrir"):
            self.assertIn(step, result["green"])
        self.assertEqual(deliberation("x", "feature", record_count=9999),
                         deliberation("x", "feature", record_count=10001))

    def test_invalid_flow_rejected(self):
        with self.assertRaises(ValueError):
            deliberation('tarea', 'unknown')


if __name__ == '__main__':
    unittest.main()
