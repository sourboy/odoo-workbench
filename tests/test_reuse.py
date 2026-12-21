import json
import unittest

from odoo_skills_mcp import server


class ReuseTests(unittest.TestCase):
    def test_import_selects_native_and_only_installable_exact_series_addons(self):
        def lookup(version):
            return json.loads(server.find_existing_addons('importación masiva por CSV', version))

        v18 = lookup('18.0')
        allowed18 = {item['addon']: item for item in v18['candidates']}
        self.assertIn('base_import', allowed18)
        addon = allowed18['base_import_async']
        self.assertTrue(addon['version'].startswith('18.0.'))
        self.assertIn('queue_job', addon['depends'])
        self.assertIn(addon['commit'], addon['manifest'])
        self.assertEqual(addon['integration_test'], 'not-run')

        v19 = lookup('19')
        self.assertNotIn('base_import_async', {item['addon'] for item in v19['candidates']})
        excluded = {item['addon']: item for item in v19['unresolved_or_excluded']}
        self.assertEqual(excluded['base_import_async']['reason'], 'manifest_not_installable')

    def test_v20_catalog_does_not_offer_unported_async_import(self):
        imports = json.loads(server.find_existing_addons("importación masiva por CSV", "20"))
        self.assertIn("base_import", {item["addon"] for item in imports["candidates"]})
        self.assertEqual(next(item for item in imports["unresolved_or_excluded"]
                              if item["addon"] == "base_import_async")["reason"], "manifest_not_installable")
        excel = json.loads(server.find_existing_addons("reporte Excel", "20"))
        self.assertTrue(any(item["addon"] == "report_xlsx" and item["version"].startswith("20.0.")
                            for item in excel["candidates"]))

    def test_absent_series_or_manifest_keeps_search_open(self):
        unknown = json.loads(server.find_existing_addons('reporte Excel'))
        self.assertEqual(unknown['status'], 'needs_target_series')
        self.assertFalse(unknown['candidates'])
        self.assertIn('community', unknown['search_sources'])

        sql19 = json.loads(server.find_existing_addons('sql_export', '19'))
        self.assertEqual(sql19['status'], 'no_curated_candidate')
        self.assertEqual(sql19['unresolved_or_excluded'][0]['reason'], 'no_manifest_evidence_for_series')

    def test_blueprint_requires_integration_evidence_even_when_there_is_a_candidate(self):
        data = json.loads(server.get_development_blueprint('crear módulo reporte Excel', '18', operation='report'))
        self.assertIn('report_xlsx', {item['addon'] for item in data['reuse_review']['candidates']})
        self.assertEqual(data['release_status'], 'requires_project_validation')
        self.assertEqual(set(data['review_evidence']), {'architecture', 'database', 'quality', 'engineering'})

    def test_debugging_routes_mixed_symptom_to_both_runbooks(self):
        data = json.loads(server.get_debugging_plan('jobs lentos: alto consumo de memoria y deadlock', '18'))
        self.assertEqual(data['series'], '18.0')
        self.assertIn('transactions-jobs.md', data['references'])
        self.assertIn('performance.md', data['references'])
        for reference in data['references']:
            self.assertFalse(server.read_skill_reference(data['skill'], reference, '18').startswith('ERROR'))

    def test_catalog_contains_pin_and_manifest_identity_for_each_series(self):
        path = server._find_default_skills_dir() / 'addon_catalog.json'
        catalog = json.loads(path.read_text())
        for item in catalog['addons']:
            entries = item['series']
            self.assertTrue(entries)
            for series, manifest in entries.items():
                with self.subTest(addon=item['addon'], series=series):
                    self.assertRegex(series, r'^(?:1[5-9]|20)\.0$')
                    self.assertRegex(manifest['commit'], r'^[a-f0-9]{40}$')
                    self.assertRegex(manifest['manifest_sha256'], r'^[a-f0-9]{64}$')
                    self.assertIsInstance(manifest['installable'], bool)
                    self.assertIsInstance(manifest['depends'], list)
