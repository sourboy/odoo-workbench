"""Anonymized historical failure modes and compatible control changes."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from odoo_dev import api
from odoo_dev.acceptance import acceptance_cases
from odoo_dev.risk import assess_risk


class RegressionCases(unittest.TestCase):
    def risk(self, domain, extra=""):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'ledger_demo'
            path.mkdir()
            (path / '__manifest__.py').write_text("{'name':'Example','depends':['base'],'version':'18.0.1.0.0'}")
            (path / '__init__.py').write_text('from . import example')
            (path / 'example.py').write_text(
                "def previous(model, rows):\n"
                f"    return model.search({domain}{extra}).mapped('number')\n")
            return assess_risk(path, '18', strict=True)

    def test_sparse_predecessors_require_load_and_reconciliation(self):
        domain = """[('journal_id', '=', 1), ('number', '>=', min(rows.mapped('number')) - 1),
                      ('number', '<=', max(rows.mapped('number')) - 1)]"""
        risk = self.risk(domain)
        self.assertFalse(risk['ok'])
        self.assertEqual(risk['affected_rows'], None)
        self.assertEqual([f['rule'] for f in risk['findings']], ['orm.sparse_range'])
        self.assertTrue({'load', 'reconciliation'} <= set(risk['required_evidence']))
        cases = {c['id']: c for c in acceptance_cases(risk)}
        self.assertIn('volume-bound', cases)
        self.assertEqual(cases['volume-bound']['status'], 'pending')
        self.assertTrue(self.risk(domain, ', limit=50')['ok'])

    def test_compatible_controls(self):
        for domain in ("[('number','in',rows)]", "[('number','>=',1), ('number','<=',100)]",
                       "[('date','>=',min(rows)), ('other','<=',max(rows))]",
                       "[('number','>=',min(rows)), ('number','<=',max(other))]"):
            with self.subTest(domain=domain):
                self.assertTrue(self.risk(domain)['ok'])

    def test_cases_available_via_public_adapters(self):
        for symptom, case in [
            ('MemoryError al contabilizar secuencias dispersas', 'sparse-sequences'),
            ('ClickHouse código 62 al paginar el libro mayor', 'ch-pagination'),
            ('ClickHouse FINAL vuelve a contar borrados de PeerDB', 'ch-tombstones'),
            ('Desconexión de ClickHouse, fallback a PostgreSQL', 'ch-fallback'),
            ('IVA de factura gravada aparece como exenta', 'tax-null'),
            ('Cola de reintentos con índice parcial', 'retry-index'),
            ('QWeb con importes grandes en pantalla estrecha', 'large-amounts'),
        ]:
            with self.subTest(case=case):
                debug = json.loads(api.get_debugging_plan(symptom, '18'))
                plan = json.loads(api.get_development_blueprint(symptom, '18'))
                self.assertEqual(plan['case_checks'], debug['case_checks'])
                row = next(item for item in plan['case_checks'] if item['id'] == case)
                self.assertEqual(row['origin_series'], '18.0')
                self.assertIn(case, api.read_skill_reference(row['skill'], row['reference'], '18'))

    def test_cross_version_and_irrelevant_query(self):
        self.assertFalse(json.loads(api.get_development_blueprint('Crear un contacto', '18')).get('case_checks'))
        self.assertFalse(json.loads(api.get_debugging_plan('Error de conexión a PostgreSQL', '19')).get('case_checks'))
        result = json.loads(api.get_debugging_plan('MemoryError en _compute_made_sequence_gap', '19'))
        self.assertTrue(result['case_checks'][0]['different_series'])
        self.assertEqual(result['case_checks'][0]['origin_series'], '18.0')
        self.assertLessEqual(len(result['case_checks']), 3)
