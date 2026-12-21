import unittest
from odoo_dev.dashboard import render_dashboard

class DashboardTests(unittest.TestCase):
    def test_offline_safe_interactive_document(self):
        graph={'nodes':[{'id':'addon:a','label':'<script>x</script>','kind':'addon'}], 'links':[]}
        report={'series':'18.0','risk':'critical','coverage':{'addons':1,'with_tests':0,'runtime':'not-run'},'actions':[],'security':{'errors':1,'warnings':0}}
        page=render_dashboard(graph,report)
        self.assertIn('lang="es"',page)
        self.assertIn('textContent',page)
        self.assertNotIn('<script>x</script>',page)
        self.assertIn('No ejecutada',page)
        self.assertNotIn('<script src=',page)
    def test_missing_optional_keys(self):
        self.assertIn('Todos los tipos',render_dashboard({},{}))

if __name__=='__main__': unittest.main()
