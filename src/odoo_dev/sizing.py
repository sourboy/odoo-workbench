"""Conservative sizing scenarios for PostgreSQL 17 and Odoo on Linux."""

from math import floor, isfinite


def infrastructure_baseline(
    postgres_ram_mib: int = 0,
    postgres_cpus: float = 0,
    peak_queries: int = 0,
    query_budget_mib: int = 0,
    work_mem_units_per_query: int = 0,
    odoo_ram_mib: int = 0,
    odoo_http_cpus: float = 0,
    worker_peak_mib: int = 0,
    odoo_reserved_mib: int = 0,
) -> dict:
    """Calculate a starting scenario from effective budgets, never from host totals."""
    inputs = locals().copy()
    if any(not isfinite(value) or value < 0 for value in inputs.values()):
        raise ValueError("Sizing inputs must be finite and non-negative; zero means unknown")

    settings = {}
    odoo_settings = {}
    pending = []
    scenario = {}

    if postgres_ram_mib >= 1024:
        # PostgreSQL's documented starting point for a dedicated database budget.
        settings["shared_buffers"] = f"{postgres_ram_mib // 4}MB"
    else:
        pending.append("Confirm a dedicated PostgreSQL budget of at least 1024 MiB before sizing shared_buffers")

    if peak_queries and query_budget_mib and work_mem_units_per_query and postgres_ram_mib:
        shared_mib = postgres_ram_mib // 4 if "shared_buffers" in settings else 0
        if query_budget_mib + shared_mib >= postgres_ram_mib:
            raise ValueError("Query budget must leave room for shared buffers, backend memory and maintenance")
        denominator = peak_queries * work_mem_units_per_query
        ceiling_kib = query_budget_mib * 1024 // denominator
        scenario["work_mem_ceiling_kib"] = ceiling_kib
        if ceiling_kib >= 64:
            settings["work_mem"] = f"{min(4096, ceiling_kib)}kB"
        else:
            pending.append("Workload exceeds this query budget at PostgreSQL's minimum work_mem; reduce concurrency or revise the plan")
    else:
        pending.append("Measure peak active queries and plan memory units before adjusting work_mem")

    if odoo_ram_mib and odoo_http_cpus and worker_peak_mib and odoo_reserved_mib:
        if odoo_reserved_mib >= odoo_ram_mib:
            raise ValueError("Odoo reserve must be smaller than the effective Odoo memory budget")
        http_memory_mib = odoo_ram_mib - odoo_reserved_mib
        memory_ceiling = http_memory_mib // worker_peak_mib
        cpu_start = max(1, floor(odoo_http_cpus))
        scenario.update(odoo_http_memory_mib=http_memory_mib, odoo_workers_by_memory=memory_ceiling,
                        odoo_workers_cpu_start=cpu_start)
        if memory_ceiling:
            odoo_settings["workers"] = min(memory_ceiling, cpu_start)
        else:
            pending.append("No HTTP worker fits after reserving non-HTTP memory; reduce peak usage or increase Odoo budget")
    else:
        pending.append("Measure HTTP worker peak and reserve for cron, evented processes and margin before choosing workers")

    return {
        "status": "staging_candidate" if settings or odoo_settings else "needs_measurements",
        "scope": "PostgreSQL 17 and Odoo multiprocess on Linux",
        "inputs": inputs,
        "postgresql": settings,
        "odoo": odoo_settings,
        "scenario": scenario,
        "pending": pending,
        "measure_separately": [
            "PostgreSQL client slots and per-process Odoo pools",
            "Storage latency, temp files, WAL, autovacuum and replication lag",
            "Container memory peaks during concurrent HTTP, cron, reports and CDC",
        ],
        "reference": "devops/odoo_infrastructure/references/sizing-calculator.md",
    }
