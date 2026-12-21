"""Bounded, read-only inputs for the Odoo graph and security controls."""
import os
from pathlib import Path

from .checksums import SKIP
from .guidance import major_version
from .inventory import MODULE, inspect_project, read_source


def addon_sources(root, version, suffixes):
    root = Path(root).expanduser()
    if root.is_symlink():
        raise ValueError("Usa un árbol sin enlaces.")
    root = root.resolve()
    series = f"{major_version(version)}.0"
    scan = inspect_project(root, _review=True)
    if not scan["addon_count"] or scan["problems"] or scan["duplicate_names"]:
        raise ValueError("Inventario vacío, incompleto o con módulos duplicados.")
    if any(entry["series"] != series for entry in scan["checkout"]):
        raise ValueError("La fuente difiere de la serie solicitada.")

    def unreadable(exc):
        raise ValueError("Directorio inaccesible en el árbol de addons.") from exc

    count = total = 0
    for addon in scan["addons"]:
        if not MODULE.fullmatch(addon["name"]) or addon["series_hint"] not in {None, series}:
            raise ValueError("Nombre de addon o serie incompatible.")
        for base, dirs, files in os.walk(root / addon["path"], onerror=unreadable):
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP)
            if any((Path(base) / d).is_symlink() for d in dirs):
                raise ValueError("Carpeta enlazada dentro del addon.")
            for name in sorted(files):
                path = Path(base) / name
                if name.startswith(".") or path.suffix not in suffixes:
                    continue
                if path.suffix == ".csv" and name != "ir.model.access.csv":
                    continue
                if path.is_symlink() or not path.is_file():
                    raise ValueError("Se esperaba un archivo local regular.")
                count += 1
                total += path.stat().st_size
                if count > 100_000 or total > 256_000_000:
                    raise ValueError("Divide el análisis en árboles de menor tamaño.")
                yield addon, path.relative_to(root).as_posix(), read_source(path)
