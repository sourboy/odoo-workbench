"""Exercise real MCP stdio negotiation and tool calls, not just Python functions."""
import json
from importlib.util import find_spec
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

if find_spec("mcp") is None:
    raise unittest.SkipTest("Optional MCP transport not installed")

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class ProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_local_learning_stays_private_and_revocable(self):
        import os
        from unittest.mock import patch
        from test_learning import example, QUESTION
        from odoo_dev import cli
        with TemporaryDirectory() as tmp:
            folder, source, env = example(Path(tmp).resolve())
            with patch.dict(os.environ, env):
                result = cli.execute(cli.parser().parse_args(["learn", "enable", str(folder), "-v", "19"]))
                self.assertTrue(result["ok"])
            params = StdioServerParameters(command=sys.executable, env=env,
                                          args=["-c", "from odoo_skills_mcp.server import main; main()"])
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as client:
                    await client.initialize()
                    for expected in (True, False):
                        if not expected:
                            source.write_text("class IrConfig_Parameter: pass")
                        result = await client.call_tool("get_debugging_plan", {
                            "symptom": QUESTION, "odoo_version": "19"})
                        self.assertFalse(result.isError)
                        self.assertNotIn("CANARY", str(result))
                        row, = json.loads(result.content[0].text)["case_checks"]
                        self.assertEqual("local_check" in row, expected)

    async def test_stdio(self):
        import os
        with TemporaryDirectory() as home_tmp:
            env = {**os.environ, "HOME": home_tmp,
                   "ODOO_DEV_SOURCES": str(Path(home_tmp) / "sources.json")}
            params = StdioServerParameters(command=sys.executable, env=env,
                                          args=['-c', 'from odoo_skills_mcp.server import main; main()'])
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as client:
                    await client.initialize()
                    listing = await client.list_tools()
                    from odoo_dev.api import OPERATIONS
                    self.assertEqual(set(OPERATIONS), {t.name for t in listing.tools})
                    from impact_demo import example
                    with TemporaryDirectory() as tmp:
                        previous, current = Path(tmp) / "old", Path(tmp) / "new"
                        example(previous)
                        example(current, "x_delivery_code")
                        impact = await client.call_tool("get_change_impact", {
                            "project_path": str(current), "previous_path": str(previous),
                            "odoo_version": "19", "strict": True,
                        })
                        self.assertFalse(impact.isError)
                        report = json.loads(impact.content[0].text)
                        self.assertFalse(report["ok"])
                        self.assertEqual(report["references"][0]["consumer"], "route_report")
                        self.assertEqual(report["runtime_validation"], "not-run")
                        from test_delivery import source
                        tree = Path(tmp) / "source"
                        source(tree, 19)
                        for name, args, key in (
                            ("inspect_project", {"project_path": str(current), "odoo_version": "19",
                                                 "graph_target": "field:res.partner.x_route_code"}, "affected"),
                            ("review_project", {"project_path": str(current), "odoo_version": "19"}, "security"),
                            ("get_development_blueprint", {"task": "cálculo masivo", "odoo_version": "19",
                                                            "choice": "bigdata", "include_stages": True}, "engineering"),
                            ("get_workflow", {"task": "migración"}, "recommended"),
                            ("list_odoo_sources", {"folder": str(tree)}, "sources"),
                            ("review_odoo_change", {"project_path": str(current), "previous_path": str(previous),
                                                    "odoo_version": "19", "source": str(tree), "include_analysis": True}, "references"),
                            ("check_odoo_workspace", {"project_path": str(current)}, "error"),
                            ("verify_odoo_api", {"source": str(tree), "odoo_version": "19", "model": "res.partner",
                                                 "fields": "name"}, "checks"),
                            ("get_module_risk", {"project_path": str(current), "odoo_version": "19"}, "level"),
                        ):
                            answer = await client.call_tool(name, args)
                            self.assertFalse(answer.isError)
                            payload = json.loads(answer.content[0].text)
                            self.assertIn(key, payload)
                            if name == "review_odoo_change":
                                self.assertGreater(payload["graph"]["nodes"], 0)
                                self.assertIn("impact", {a["code"] for a in payload["actions"]})
                                checks = {case["id"]: case for case in payload["acceptance_cases"]}
                                self.assertIn("route_report", checks["contract-consumers"]["action"])
                                self.assertIn(".xml", checks["consumer-reports"]["action"])
                                self.assertTrue(all(c["status"] == "pending" for c in checks.values()))
                                self.assertEqual(payload["release_status"], "blocked")
                    self.assertIn('new_module_workflow', {p.name for p in (await client.list_prompts()).prompts})
                    for operation, arg in (("get_debugging_plan", "symptom"), ("get_development_blueprint", "task")):
                        response = await client.call_tool(operation, {
                            arg: "Código 62 al paginar en ClickHouse", "odoo_version": "18"})
                        self.assertFalse(response.isError)
                        self.assertEqual(json.loads(response.content[0].text)["case_checks"][0]["id"], "ch-pagination")
                        response = await client.call_tool(operation, {
                            arg: "AccessError en hr.version", "odoo_version": "19"})
                        self.assertFalse(response.isError)
                        check, = json.loads(response.content[0].text)["case_checks"]
                        self.assertEqual((check["id"], check["origin_series"]), ("employee-access", "19.0"))
                    result = await client.call_tool('get_development_blueprint', {
                        'task': 'reporte nativo', 'odoo_version': '18',
                        'operation': 'report', 'record_count': 2000000,
                    })
                    self.assertFalse(result.isError)
                    data = json.loads(result.content[0].text)
                    self.assertIn("counterexample", data["challenge"])
                    self.assertEqual(data['version']['version'], '18.0')
                    self.assertEqual(data['workload']['operation'], 'report')
                    snippets = await client.call_tool('get_code_examples', {
                        'skill_directory': 'odoo_constraints', 'odoo_version': '19.0',
                    })
                    self.assertFalse(snippets.isError)
                    self.assertIn('models.Constraint', snippets.content[0].text)
                    self.assertNotIn('_sql_constraints =', snippets.content[0].text)
                    status = await client.call_tool('get_skill_status', {'skill_directory': 'odoo_constraints'})
                    self.assertEqual(json.loads(status.content[0].text)[0]['runtime_validation'], 'not-run')
