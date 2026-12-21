import tempfile
import unittest
from pathlib import Path
from odoo_dev.security_review import security_review

class SecurityReviewTests(unittest.TestCase):
    def test_acl_headers_permissions_and_python_ast(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); addon = root / "demo"; (addon / "security").mkdir(parents=True)
            (addon / "__manifest__.py").write_text("{}")
            (addon / "security" / "ir.model.access.csv").write_text('id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\nro,read,model_x,,1,0,0,0\nwrite,"quoted",model_x,,1,0,1,0\n')
            (addon / "models.py").write_text("# self.env['x'].sudo()\nrecords = self.env['x'].sudo()\n")
            result = security_review(root, "19.0")
            self.assertFalse(result["ok"])
            self.assertEqual([x["rule"] for x in result["findings"]].count("acl.global_write"), 1)
            self.assertEqual([x["rule"] for x in result["findings"]].count("security.sudo"), 1)
            self.assertEqual(result["warnings"], 1)

    def test_no_addons_blocks(self):
        with tempfile.TemporaryDirectory() as temp:
            result = security_review(Path(temp), "18.0")
            self.assertFalse(result["ok"])
            self.assertEqual(result["findings"][0]["rule"], "control.incomplete")

    def test_strix_inspired_sqli_exec_and_route_checks(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            addon = root / "demo"
            (addon / "controllers").mkdir(parents=True)
            (addon / "tests").mkdir(parents=True)
            (addon / "__manifest__.py").write_text("{'version': '19.0.1.0.0'}")
            (addon / "models.py").write_text(
                "import subprocess\n"
                "def bad(cr, user_input):\n"
                "    cr.execute(f'SELECT * FROM res_partner WHERE name = {user_input}')\n"
                "    cr.execute('SELECT * FROM res_partner WHERE id = %s' % user_input)\n"
                "    eval(user_input)\n"
                "    subprocess.run(user_input, shell=True)\n"
                "def safe(cr, user_input):\n"
                "    cr.execute('SELECT id FROM res_partner WHERE name = %s', (user_input,))\n"
                "    subprocess.run(['echo', user_input], check=True)\n"
            )
            (addon / "controllers" / "main.py").write_text(
                "from odoo import http\n"
                "class Main(http.Controller):\n"
                "    @http.route('/webhook', type='jsonrpc', auth='none', csrf=False)\n"
                "    def hook(self): return {}\n"
                "    @http.route('/private', type='http', auth='user')\n"
                "    def private(self): return 'ok'\n"
            )
            # Test files should not produce false alarms on eval/sudo helpers.
            (addon / "tests" / "test_demo.py").write_text("eval('1 + 1')\n")

            result = security_review(root, "19.0")
            rules = [f["rule"] for f in result["findings"]]
            self.assertFalse(result["ok"])
            self.assertEqual(rules.count("sql.dynamic"), 2)
            self.assertEqual(rules.count("code.exec"), 2)
            self.assertEqual(rules.count("http.public_route"), 1)
            self.assertEqual(rules.count("http.csrf_disabled"), 1)
            self.assertEqual(result["errors"], 2)
            self.assertEqual(result["warnings"], 4)


if __name__ == "__main__":
    unittest.main()
