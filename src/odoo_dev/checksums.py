"""Shared by protected CI and the optional Odoo installation wizard."""
import hashlib
import os
from pathlib import Path

SKIP = {"node_modules", "venv", "__pycache__", "dist", "build", "filestore", "pgdata",
        "postgres-data", "backups", "coverage", "site-packages"}


def tree_hash(folder):
    """Bind evidence to the complete selected source tree, including binaries and translations."""
    digest = hashlib.sha256()
    root = Path(folder).expanduser().resolve()
    count = 0
    def unreadable(exc):
        raise ValueError("No se pudo leer el árbol del candidato.") from exc
    for parent, dirs, files in os.walk(root, onerror=unreadable):
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.startswith("."))
        if any((Path(parent) / d).is_symlink() for d in dirs):
            raise ValueError("La entrega requiere un árbol sin carpetas enlazadas.")
        for filename in sorted(files):
            if filename.startswith(".") or filename.endswith((".pyc", ".pyo")):
                continue
            file = Path(parent) / filename
            count += 1
            if count > 100_000 or file.is_symlink() or not file.is_file():
                raise ValueError("Verifica enlaces, tamaño y archivos especiales del candidato.")
            h = hashlib.sha256()
            with file.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    h.update(chunk)
            digest.update(file.relative_to(root).as_posix().encode() + b"\0" + h.digest())
    return digest.hexdigest()
