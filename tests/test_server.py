import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from odoo_dev import api as server
from odoo_skills_mcp.validate import validate_catalog


class ServerTests(unittest.TestCase):
    def test_manifest_detection(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / '__manifest__.py'
            for raw, expected in [("{'version': '18.0.1.0.0'}", '18.0'),
                                  ("{}", None), ("{'version': '1.0'}", None),
                                  ("{'version': '14.0.1.0.0'}", None),
                                  ("{'version': 18}", None), ("[]", None),
                                  ("__import__('os').getcwd()", None)]:
                with self.subTest(raw=raw):
                    path.write_text(raw)
                    self.assertEqual(json.loads(server.detect_odoo_version(str(path)))['version'], expected)

    def test_version_transitions(self):
        for feature, first, second, expected in [
            ('attrs', '16', '17', ['attrs / states', 'direct expressions']),
            ('tree', '17', '18', ['tree', 'list']),
            ('numbercall', '17', '18', ['available', 'removed']),
        ]:
            data = json.loads(server.check_version_compatibility(feature, first, second))
            self.assertEqual(list(data['versions'].values()), expected)
            self.assertTrue(data['sources'])

    def test_unknown_versions_and_features(self):
        self.assertIn('error', json.loads(server.check_version_compatibility('attrs', '21')))
        self.assertEqual(json.loads(server.check_version_compatibility('invented_api', '19'))['status'],
                         'needs_source_verification')

    def test_millions_do_not_replace_business_writes(self):
        data = json.loads(server.get_bigdata_decision(20_000_000, 'write'))
        self.assertIn('ORM', data['approach'])
        self.assertNotEqual(data['approach'], json.loads(server.get_bigdata_decision(20_000_000, 'report'))['approach'])

    def test_invalid_workloads(self):
        for count, operation in [(-1, 'read'), (1, 'typo')]:
            self.assertIn('error', json.loads(server.get_bigdata_decision(count, operation)))
        self.assertIsNone(json.loads(server.get_bigdata_decision())['record_count'])

    def test_spanish_routing(self):
        for task, skill in [('crear módulo', 'core/odoo_new_application'),
                            ('aplicación nativa sin sobrescribir', 'core/odoo_native_extension'),
                            ('analítica ClickHouse', 'business/odoo_analytics_pipeline'),
                            ('reporte Excel', 'views/odoo_xlsx_reports')]:
            with self.subTest(task=task):
                self.assertIn(skill, server.find_skill_for_task(task, '18'))

    def test_new_skills_discovered_without_intent_map(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            skill = root / 'custom' / 'telemetry'
            skill.mkdir(parents=True)
            (skill / 'SKILL.md').write_text('---\nname: telemetry\ndescription: telemetría odómetros\n---\n# Test\n')
            with patch.object(server, 'SKILL_ROOTS', [root]):
                self.assertIn('custom/telemetry', server.find_skill_for_task('telemetría odómetros'))

    def test_reference_traversal_and_symlink(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            skill = root / 'skills' / 'sample'
            ref = skill / 'references'
            ref.mkdir(parents=True)
            (skill / 'SKILL.md').write_text('---\nname: sample\ndescription: sample\n---\n')
            secret = root / 'outside.md'
            secret.write_text('OUTSIDE-CONTENT')
            (ref / 'link.md').symlink_to(secret)
            (ref / 'valid.md').write_text('# Valid\nlocal content')
            with patch.object(server, 'SKILL_ROOTS', [root / 'skills']):
                for target in ['../../../outside.md', 'link.md']:
                    self.assertTrue(server.read_skill_reference('sample', target).startswith('ERROR'))
                self.assertIn('local content', server.read_skill_reference('sample', 'valid.md'))
                self.assertNotIn('OUTSIDE-CONTENT', server.search_skills('CONTENT'))
                self.assertNotIn('link.md', server.list_skill_references('sample'))

    def test_references_in_code_extraction(self):
        result = server.get_code_examples('odoo_testing_core', 'TransactionCase', '18')
        self.assertIn('TransactionCase', result)

    def test_blueprint_unknown_version(self):
        data = json.loads(server.get_development_blueprint('reporte contable'))
        self.assertIsNone(data['version'])
        self.assertTrue(data['missing_context'])
        self.assertIn('error', json.loads(server.get_development_blueprint('reporte', '99')))

    def test_case_template_remains_draft(self):
        data = json.loads(server.get_case_template('importación de eventos', '18'))
        self.assertEqual(data['status'], 'draft')
        self.assertEqual(data['tests_and_results'], [])

    def test_catalog(self):
        self.assertFalse(validate_catalog()['errors'])
        self.assertGreaterEqual(validate_catalog()['skills'], 48)


if __name__ == '__main__':
    unittest.main()
