"""Portable Odoo preferences. No paths, commands, secrets or deployment policy."""
import json
from pathlib import Path

from .inventory import read_source
from .sources import series
from .workflows import workflow

PROFILE = ".odoo-dev-project.json"
WORKSPACE_MARKER = ".odoo-dev.json"
STACK_MANIFEST = "odoo-stack.json"


def profile(version, choice="auto", steps=""):
    if choice == "auto":
        if steps:
            raise ValueError("Para personalizar pasos selecciona un flujo con --workflow.")
        order = []
    else:
        order = workflow(choice=choice, steps=steps)["steps"]
    return {"schema": 1, "series": series(version), "workflow": choice, "steps": order}


def _fallback_series(folder):
    """Detect Odoo series from workspace or stack metadata when no project profile exists."""
    for filename in (WORKSPACE_MARKER, STACK_MANIFEST):
        candidate = folder / filename
        if not candidate.is_file() or candidate.is_symlink():
            continue
        try:
            if candidate.stat().st_size > 65536:
                continue
            data = json.loads(read_source(candidate))
            raw = data.get("series") if isinstance(data, dict) else None
            if isinstance(raw, str) and raw.strip():
                return profile(raw)
        except (KeyError, TypeError, ValueError, RecursionError, OSError):
            continue
    return None


def load_profile(directory):
    """Use only the closest profile. A nested repository is an independent scope."""
    start = Path(directory or ".").expanduser().resolve()
    for folder in (start, *start.parents):
        file = folder / PROFILE
        if file.exists() or file.is_symlink():
            try:
                if file.is_symlink() or file.stat().st_size > 4096:
                    raise ValueError
                data = json.loads(read_source(file))
                if (not isinstance(data, dict) or type(data.get("schema")) is not int or
                        not isinstance(data.get("steps"), list) or not isinstance(data.get("workflow"), str)
                        or not isinstance(data.get("series"), str)
                        or data != profile(data["series"], data["workflow"], ",".join(data["steps"]))):
                    raise ValueError
                return data
            except (KeyError, TypeError, ValueError, RecursionError, OSError) as exc:
                raise ValueError(f"Perfil inválido en {PROFILE}. Revísalo o usa --no-project.") from exc
        detected = _fallback_series(folder)
        if detected:
            return detected
        if (folder / ".git").exists() or folder == Path.home():
            break
    return None


def find_workspace_root(directory=None):
    """Return the enclosing workspace root when inside a workspace created by odoo-dev."""
    start = Path(directory or ".").expanduser().resolve()
    for folder in (start, *start.parents):
        marker = folder / WORKSPACE_MARKER
        if marker.is_file() and not marker.is_symlink():
            return folder
        if folder == Path.home():
            break
    return None


def initialize(folder, version, choice, steps, *, dry_run=False):
    root = Path(folder).expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Indica una carpeta de proyecto existente.")
    path = root / PROFILE
    config = profile(version, choice, steps)
    if path.is_symlink():
        raise ValueError("El perfil no puede ser un enlace.")
    if path.exists():
        if load_profile(root) != config:
            raise ValueError(f"Ya existe otro perfil. Revisa {PROFILE} antes de modificar la configuración.")
        status = "current"
    elif dry_run:
        status = "would_create"
    else:
        with path.open("x", encoding="utf-8", newline="\n") as output:
            json.dump(config, output, indent=2)
            output.write("\n")
        status = "created"
    return {"ok": True, "path": str(path), "status": status, **config}


def apply_profile(args):
    """Explicit CLI options take precedence. Never pass a project file to the delivery gate."""
    if not getattr(args, "uses_project", False) or args.no_project:
        return
    config = load_profile(getattr(args, "path", None))
    if not config:
        return
    if getattr(args, "odoo_version", "") and series(args.odoo_version) != config["series"]:
        # A one-off comparison with another series must not inherit its workflow either.
        return
    if hasattr(args, "odoo_version"):
        args.odoo_version = config["series"]
    if (config["workflow"] != "auto" and hasattr(args, "config") and not args.config and
            not any(getattr(args, name, "") for name in ("workflow", "steps", "choose"))):
        args.config = {key: config[key] for key in ("workflow", "steps")}
