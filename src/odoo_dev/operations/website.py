"""Execute only the shipped offline auditor, independent of custom skill roots."""
from pathlib import Path
import runpy


def bundled_skills() -> Path:
    # Prefer the wheel or frozen application over an unrelated sibling directory.
    bundled = Path(__file__).parents[1] / "skills"
    if bundled.is_dir():
        return bundled
    source_skills = Path(__file__).resolve().parents[3] / "skills"
    if source_skills.is_dir():
        return source_skills

    raise FileNotFoundError(
        "Could not find the skills/ directory. "
        "Re-install the package or run from the repository root."
    )


def audit(path):
    script = bundled_skills() / "views/odoo_website_design/scripts/audit_website.py"
    return runpy.run_path(str(script))["audit"]([Path(path)])
