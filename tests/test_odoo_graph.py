import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from impact_demo import example, write
from odoo_dev.odoo_graph import build_graph, export_private, summarize


class GraphTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.parent = Path(tmp.name).resolve()
        self.root = self.parent / "addons"
        example(self.root)

    def test_consumers_and_inference(self):
        write(self.root, "route_base/totals.py", """class Sample:
    _inherit = 'res.partner'
    total = fields.Integer(compute='_compute_amount')
    @api.depends('x_route_code')
    def _compute_amount(self):
        self.env.cr.execute('SELECT id FROM res_partner WHERE id = 42')
        self.env.ref('route_report.route_action')
        self._compute_amount()
raise Exception('never execute or copy these words')
""")
        write(self.root, "route_report/view.xml", """<odoo><record id="form" model="ir.ui.view">
<field name="model">res.partner</field><field name="arch" type="xml">
<form><field name="total"/><field name="related"><list><field name="other"/></list></field></form>
</field></record></odoo>""")
        write(self.root, "route_report/cron.xml", """<odoo><record id="job" model="ir.cron">
<field name="code">model._compute_amount()</field></record></odoo>""")
        write(self.root, "route_report/list.js", "import {x} from '@web/core'; static template = 'route_report.form';")
        graph = build_graph(self.root, "19.0")
        self.assertEqual(graph, build_graph(self.root, "19"))
        blob = json.dumps(graph)
        for unwanted in (str(self.parent), "SELECT id", "never execute", "res.partner.other", "test_route"):
            self.assertNotIn(unwanted, blob)
        self.assertTrue({"owl", "imports", "possible_callback", "default_table"} <= {e["relation"] for e in graph["links"]})
        result = summarize(graph, "field:res.partner.x_route_code", 4)
        rel = {row["relation"]: row["confidence"] for row in result["relations"]}
        self.assertEqual(rel["report_field"], "INFERRED")
        self.assertEqual(rel["displays"], "EXTRACTED")
        self.assertTrue({"depends", "computed_by", "renders"} <= rel.keys())
        for target, depth in [("unknown", 1), ("res.partner", 7)]:
            with self.assertRaises(ValueError):
                summarize(graph, target, depth)

    def test_private_export_and_guards(self):
        graph = build_graph(self.root, "19")
        out = self.parent / "g.json"
        export_private(graph, out, self.root)
        self.assertEqual(out.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(FileExistsError):
            export_private(graph, out, self.root)
        with self.assertRaises(ValueError):
            export_private(graph, self.root / "g.json", self.root)
        (self.parent / ".git").mkdir()
        with self.assertRaises(ValueError):
            export_private(graph, self.parent / "another.json", self.root)
        with self.assertRaises(ValueError):
            build_graph(self.root, "18")
        write(self.root, "route_base/bad.xml", "<odoo>")
        with self.assertRaises(ValueError):
            build_graph(self.root, "19")

    def test_worker_gets_only_opaque_identifiers(self):
        class Stub:
            returncode = 0
            async def communicate(self, raw):
                self.payload = json.loads(raw)
                return json.dumps({n["id"]: 0 for n in self.payload["nodes"]}).encode(), b""
        proc = Stub()
        python = self.parent / ".local/share/odoo-dev/graphify/bin/python"
        python.parent.mkdir(parents=True)
        python.touch()
        with patch("pathlib.Path.home", return_value=self.parent), patch(
                "asyncio.create_subprocess_exec", return_value=proc) as start:
            graph = build_graph(self.root, "19", graphify=True)
        self.assertEqual(graph["graph"]["communities"], 1)
        self.assertNotIn("route", json.dumps(proc.payload))
        self.assertEqual(set(start.call_args.kwargs["env"]), {"HOME", "PATH", "TMPDIR"})
