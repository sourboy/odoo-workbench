import unittest

from odoo_skills_mcp.sizing import infrastructure_baseline


class SizingTests(unittest.TestCase):
    def test_example_budget_only_proposes_shared_buffers(self):
        result = infrastructure_baseline(postgres_ram_mib=8192, postgres_cpus=4)
        self.assertEqual(result["postgresql"], {"shared_buffers": "2048MB"})
        self.assertEqual(result["odoo"], {})

    def test_work_mem_accounts_for_active_queries_and_parallel_plan_units(self):
        settings = infrastructure_baseline(
            postgres_ram_mib=9216, peak_queries=16, query_budget_mib=256,
            work_mem_units_per_query=8,
        )["postgresql"]
        self.assertEqual(settings["work_mem"], "2048kB")
        settings = infrastructure_baseline(
            postgres_ram_mib=9216, peak_queries=100, query_budget_mib=4,
            work_mem_units_per_query=4,
        )["postgresql"]
        self.assertNotIn("work_mem", settings)

    def test_worker_count_respects_memory_and_cpu(self):
        inputs = dict(odoo_ram_mib=5120, worker_peak_mib=1600, odoo_reserved_mib=1400)
        self.assertEqual(infrastructure_baseline(**inputs, odoo_http_cpus=4)["odoo"]["workers"], 2)
        self.assertEqual(infrastructure_baseline(**inputs, odoo_http_cpus=1.5)["odoo"]["workers"], 1)
        inputs["odoo_reserved_mib"] = 4000
        self.assertNotIn("workers", infrastructure_baseline(**inputs, odoo_http_cpus=4)["odoo"])

    def test_invalid_or_overcommitted_budgets(self):
        for kwargs in [
            {"postgres_cpus": float("nan")},
            {"postgres_ram_mib": -1},
            {"postgres_ram_mib": 9216, "peak_queries": 8, "query_budget_mib": 7000,
             "work_mem_units_per_query": 2},
            {"odoo_ram_mib": 2048, "odoo_reserved_mib": 2048, "odoo_http_cpus": 2,
             "worker_peak_mib": 512},
        ]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                infrastructure_baseline(**kwargs)
