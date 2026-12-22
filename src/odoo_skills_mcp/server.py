"""Optional MCP transport and legacy command line entry point."""
import sys
from functools import lru_cache

from odoo_dev import api


@lru_cache(maxsize=1)
def create_server():
    try:
        from mcp.server.fastmcp import FastMCP
    except ModuleNotFoundError as exc:
        if exc.name != "mcp":
            raise
        raise SystemExit("MCP adapter missing. Use odoo-workbench (odoo-dev) or install the optional [mcp] extra from the same Odoo Workbench distribution.") from exc

    mcp = FastMCP(
        "odoo-skills",
        instructions=(
            "Odoo Workbench knowledge base (Odoo 15–20). Start with get_development_blueprint(task, "
            "odoo_version) for native extensions, reports and high-volume workloads. "
            "Offer get_workflow choices and respect preferences. Use list_odoo_sources and verify_odoo_api "
            "before relying on native APIs. For migrations verify both trees. Ask for missing source paths. "
            "For multi-stage work request include_stages and follow the skill for the current step. "
            "Use check_odoo_workspace for managed projects. Run review_odoo_change after edits. "
            "For cross-module work set include_analysis, follow actions in priority order and use "
            "inspect_project with graph_target for specific consumers. Separate inferred edges from evidence. "
            "Report unresolved references, test evidence and release blockers. Never issue approval. "
            "Run get_module_risk before changes to data, storage or computed fields. Require the protected CI gate. "
            "An addon manifest is a version hint, not proof of the running server version. "
            "Check installed, OCA and community options before proposing a new addon. "
            "Use find_existing_addons for manifest evidence, then verify fit and integration on the target stack. "
            "For bugs use get_debugging_plan and reproduce at the failing boundary before changing code. "
            "For changes use get_change_impact on previous and current addon trees. Test downstream reports. "
            "Read selected skills and relevant references before implementation. "
            "Prefer native configuration, fields, inherited views and dedicated models; "
            "justify any method override and preserve super() contracts. "
            "Keep operational writes in ORM business workflows. Choose optimizations by "
            "workload measurements, not total row count. Unknown compatibility must be "
            "verified in the target Odoo/OCA source. Use get_case_template to record "
            "anonymized, reproducible lessons; never treat an untested case as a rule."
        ),
    )
    for operation in api.OPERATIONS.values():
        mcp.tool(annotations={"readOnlyHint": True, "openWorldHint": False})(operation)
    mcp.prompt()(api.new_module_workflow)
    return mcp


def __getattr__(name):
    # Keep existing Python imports and the interactive inspector working.
    if name == "mcp":
        return create_server()
    return getattr(api, name)


def main():
    if len(sys.argv) == 1:
        create_server().run()
    elif sys.argv[1] == "setup":
        from .setup_cmd import run_setup
        run_setup(sys.argv[2:])
    else:
        from odoo_dev.cli import main as cli
        cli(sys.argv[1:])
