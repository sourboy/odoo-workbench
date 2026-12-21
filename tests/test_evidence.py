import ast
import importlib.util
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from odoo_dev import api as server
from odoo_skills_mcp.review import record_review
from odoo_skills_mcp.evidence import BLOCK, document_status, documents

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('bootstrap_audit', ROOT / 'skills/views/odoo_frontend_bootstrap/scripts/audit_bootstrap.py')
audit = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = audit
spec.loader.exec_module(audit)


class EvidenceTests(unittest.TestCase):
    def test_explicit_series(self):
        for version in ['', '18.5', '20.1', '21', 'unknown']:
            self.assertTrue(server.get_code_examples('odoo_fields', odoo_version=version).startswith('ERROR'))

    def test_version_filters(self):
        for skill, old, new, before, after in [
            ('odoo_constraints', '18', '19', '_sql_constraints', 'models.Constraint'),
            ('odoo_controllers', '18', '19', 'type="json"', 'type="jsonrpc"'),
            ('odoo_model_patterns', '17', '18', 'check_access_rights', 'records.check_access('),
            ('odoo_views_basic', '16', '18', 'attrs=', 'invisible='),
        ]:
            with self.subTest(skill=skill):
                first = server.get_code_examples(skill, odoo_version=old)
                second = server.get_code_examples(skill, odoo_version=new)
                self.assertIn(before, first)
                self.assertNotIn(after, first)
                self.assertIn(after, second)
                self.assertNotIn(before, second)
                self.assertIn('not-run', second)

    def test_unmarked_not_promoted(self):
        self.assertNotIn('def _process_page', server.get_code_examples('odoo_bigdata_patterns', odoo_version='18'))

    def test_stale_or_private_document(self):
        original = server._resolve_skill('odoo_fields').parent
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            skill = root / 'custom'
            skill.mkdir()
            doc = skill / 'SKILL.md'
            doc.write_text((original / 'SKILL.md').read_text())
            with patch.object(server, 'SKILL_ROOTS', [root]):
                self.assertNotIn('```python', server.get_code_examples('custom', odoo_version='18'))
                (skill / 'review.json').write_text((original / 'review.json').read_text())
                self.assertIn('```python', server.get_code_examples('custom', odoo_version='18'))
                doc.write_text(doc.read_text() + '\nChanged\n')
                self.assertEqual(document_status(doc, skill)['review'], 'stale-review')
                self.assertNotIn('```python', server.get_code_examples('custom', odoo_version='18'))
                self.assertNotIn('```python', server.read_skill('custom', '18'))

    def test_debugging_route(self):
        for task in ['depurar deadlock', 'depurar error multiempresa', 'debugging deadlock', 'fallo intermitente jobs']:
            self.assertIn('devops/odoo_debugging', server.find_skill_for_task(task, '18'))

    def test_reviewed_snippet_syntax(self):
        checked = 0
        for _, skill in server._all_skills():
            for doc in documents(skill):
                for match in BLOCK.finditer(doc.read_text()):
                    if not match[1]:
                        continue
                    with self.subTest(document=doc, language=match[2]):
                        meta = json.loads(match[1])
                        self.assertTrue(meta['versions'])
                        self.assertTrue(set(meta['versions']) <= set(range(15, 21)))
                        if match[2] == 'python':
                            ast.parse(match[3])
                        elif match[2] == 'xml':
                            ET.fromstring(match[3])
                        checked += 1
        self.assertGreaterEqual(checked, 40)

    def test_review_requires_evidence_and_containment(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            skill = root / 'sample'
            skill.mkdir()
            (skill / 'SKILL.md').write_text('# Example')
            with self.assertRaises(ValueError):
                record_review(skill, 'SKILL.md', 'source-reviewed', [], 'Reviewed')
            with self.assertRaises(ValueError):
                record_review(skill, '../outside.md', 'guidance-reviewed', [], 'Reviewed')
            record_review(skill, 'SKILL.md', 'guidance-reviewed', [], 'Reviewed wording only')
            self.assertEqual(document_status(skill / 'SKILL.md', skill)['review'], 'guidance-reviewed')

    def test_bootstrap_series_and_unknown(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            file = root / 'view.xml'
            file.write_text('<div data-toggle="modal" class="badge-primary"/>')
            self.assertFalse(audit.check_file(file, 'demo', 15))
            self.assertEqual(len([f for f in audit.check_file(file, 'demo', 18) if f.severity == 'ERROR']), 2)
            with self.assertRaises(ValueError):
                audit.audit_module(root)
            (root / '__manifest__.py').write_text("{'version': '15.0.1.0.0'}")
            self.assertEqual(audit.detect_version(root), 15)
