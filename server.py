"""
Backwards-compatible entry point for running from source.
Prefer:  python -m odoo_skills_mcp
Or after install:  odoo-skills-mcp
"""
from odoo_skills_mcp.server import main

if __name__ == "__main__":
    main()
else:
    from odoo_skills_mcp.server import mcp  # interactive inspector
