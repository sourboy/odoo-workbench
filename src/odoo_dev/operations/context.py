"""Resolve the active project without consulting session history."""
from pathlib import Path
import re
from typing import NamedTuple

from .. import workspace
from ..access import allowed
from ..inventory import manifest
from ..project_profile import find_workspace_root, load_profile


class Project(NamedTuple):
    root: Path
    addons: Path
    version: str

    @property
    def panel_target(self):
        return self.root if (self.root / workspace.MARKER).is_file() else self.addons


def project_at(path):
    path = Path(path).expanduser().resolve()
    if not path.is_dir() or ".secrets" in path.parts or path in (Path.home(), Path(path.anchor)):
        raise ValueError("Elige una carpeta de proyecto válida.")
    root = find_workspace_root(path) or path
    folder = root
    for name in ("addons/custom", "addons"):
        candidate = root / name
        if candidate.is_dir() and candidate.resolve() == candidate:
            folder = candidate
            break
    if (root / workspace.MARKER).is_symlink():
        raise ValueError("El registro del proyecto no puede ser un enlace.")
    if (root / workspace.MARKER).is_file():
        return Project(root, folder, workspace.check(root)["settings"]["series"])
    profile = load_profile(root)
    if profile:
        return Project(root, folder, profile["series"])
    hints = set()
    files = [folder / "__manifest__.py"]
    if not files[0].is_file():
        files = folder.glob("*/__manifest__.py")
    for file in files:
        if file.is_symlink() or file.parent.is_symlink() or file.parent.name.startswith("."):
            continue
        try:
            hints.add(manifest(file)["series_hint"])
        except (OSError, SyntaxError, ValueError, RecursionError):
            continue
    hints.discard(None)
    return Project(root, folder, hints.pop() if len(hints) == 1 else "")


def destination(folder, name):
    if not allowed("create"):
        raise PermissionError("Tu acceso es de lectura.")
    if not re.fullmatch("[a-z][a-z0-9_]{0,47}", name):
        raise ValueError("Usa letras minúsculas, números y guion bajo. Empieza con una letra.")
    dest = folder.parent / name if (folder / "__manifest__.py").is_file() else folder / name
    if dest.is_symlink() or dest.exists() or dest.parent.resolve() != dest.parent:
        raise ValueError("Elige una carpeta nueva sin enlaces.")
    return dest
