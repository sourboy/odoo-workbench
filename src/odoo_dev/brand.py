"""Single source of truth for Odoo Workbench product identity and compatibility names."""

PRODUCT_NAME = "Odoo Workbench"
COMPAT_NAME = "Odoo Dev"
BANNER_TITLE = "O D O O   W O R K B E N C H"
DISTRIBUTION_NAME = "odoo-dev-toolkit"
CLI_COMMAND = "odoo-workbench"
COMPAT_CLI_COMMAND = "odoo-dev"
MCP_COMMAND = "odoo-skills-mcp"
MCP_SERVER_NAME = "odoo-skills"


def version_banner(version: str) -> str:
    """Include both product name and legacy CLI name for full backward compatibility."""
    return f"{PRODUCT_NAME} ({COMPAT_NAME}) {version}"
