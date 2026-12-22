"""Smart workspace placement and interactive project/version picker for human TTY sessions."""
from __future__ import annotations

from pathlib import Path
import sys

from .. import hub, workspace
from ..console import ask, select_option
from ..project_profile import find_workspace_root
from ..sources import series as normalize_series


def configured_projects() -> list[dict]:
    """Return deduplicated local Odoo projects configured in the active Hub or default home."""
    roots_seen: set[str] = set()
    found: list[dict] = []
    candidates: list[Path] = []
    try:
        active = hub.active_hub()
        if active:
            candidates.append(active / "projects")
    except (OSError, ValueError):
        pass
    candidates.append(Path(workspace.HOME).expanduser())

    for base in candidates:
        try:
            rows = workspace.inventory(base)["projects"]
        except (OSError, ValueError):
            continue
        for row in rows:
            root = row.get("root", "")
            if root and root not in roots_seen:
                roots_seen.add(root)
                found.append(row)
    return found


def is_bare_module_name(path: Path) -> bool:
    """True when the user typed a bare module name like 'mi_modulo' without a path prefix."""
    raw = str(path)
    return not path.is_absolute() and len(path.parts) == 1 and "/" not in raw and "\\" not in raw and raw not in (".", "..")


def resolve_workspace_scaffold_path(ns) -> None:
    """When inside an odoo-dev workspace and given a bare module name, target addons/custom/<name>."""
    path = getattr(ns, "path", None)
    if not isinstance(path, Path) or not is_bare_module_name(path):
        return
    ws_root = find_workspace_root(Path.cwd())
    if not ws_root:
        return
    custom = ws_root / "addons/custom"
    cwd = Path.cwd().resolve()
    # Only auto-route to addons/custom if user is at workspace root or addons/ (not already inside addons/custom)
    if custom.is_dir() and cwd != custom.resolve() and not cwd.is_relative_to(custom.resolve()):
        ns.path = custom / path.name


def interactive_resolve_project(action: str, ns) -> bool:
    """Guide an interactive human user to pick a configured project or Odoo version.

    Never called in --no-input, --json, pipes or CI.
    Returns True if ns.odoo_version was resolved.
    """
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return False

    projects = configured_projects()
    if projects:
        entries = [(str(i), f"{p['name']} · Odoo {p['series']}") for i, p in enumerate(projects, 1)]
        entries.append(("c", "Usar esta carpeta e indicar versión manualmente"))
        choice = select_option(
            "No estás dentro de un proyecto configurado",
            entries,
            "  Elige un proyecto (o C para esta carpeta) › ",
        )
        if choice.isdecimal():
            idx = int(choice) - 1
            if 0 <= idx < len(projects):
                picked = projects[idx]
                ns.odoo_version = picked["series"]
                proj_root = Path(picked["root"])
                custom = proj_root / "addons/custom"
                if action == "scaffold" and isinstance(getattr(ns, "path", None), Path) and is_bare_module_name(ns.path):
                    ns.path = (custom if custom.is_dir() else proj_root) / ns.path.name
                elif action in ("review", "style", "security", "inspect", "impact", "risk", "preflight", "analyze"):
                    current_path = getattr(ns, "path", None)
                    if current_path is None or Path(current_path).resolve() == Path.cwd().resolve():
                        ns.path = custom if custom.is_dir() else proj_root
                return True
        if choice == "":
            return False

    raw = ask("  ¿Para qué versión de Odoo? [17, 18 o 19; Enter para 19] › ") or "19"
    ns.odoo_version = normalize_series(raw)
    return True
