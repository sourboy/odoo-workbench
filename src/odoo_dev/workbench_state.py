"""Local workbench state and incremental checks. Never cache source or diagnostics."""
from __future__ import annotations

from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3

from .access import allowed
from .checksums import tree_hash
from .inventory import inspect_project
from .project import review_project


class Store:
    def __init__(self, directory=None):
        self.home = directory or Path.home() / ".config/odoo-workbench"
        self.home.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = self.home / "session.db"
        if self.home.is_symlink() or self.path.is_symlink():
            raise ValueError("La carpeta de preferencias no admite enlaces.")
        self.path.touch(mode=0o600, exist_ok=True)
        with self.open() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS prefs (key TEXT PRIMARY KEY, value TEXT);
                CREATE TABLE IF NOT EXISTS history (
                    project TEXT, series TEXT, action TEXT, outcome TEXT,
                    stamp TEXT DEFAULT (datetime('now','localtime')));
            """)

    def open(self):
        return closing(sqlite3.connect(self.path, isolation_level=None))

    def get(self, key, default=None):
        with self.open() as db:
            row = db.execute("SELECT value FROM prefs WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def put(self, key, value):
        with self.open() as db:
            db.execute("INSERT OR REPLACE INTO prefs VALUES(?,?)", (key, json.dumps(value)))

    def record(self, root, version, action, status, *, scope="", baseline="", revision=""):
        from importlib.metadata import version as release
        status = f"{status} · v{release('odoo-dev-toolkit')}"
        if revision:
            status += f" · huella {revision}"
        if scope:
            status += f" · {scope}"
        if baseline:
            status += f" · base {baseline}"
        with self.open() as db:
            db.execute("INSERT INTO history(project,series,action,outcome) VALUES(?,?,?,?)",
                       (str(root), version, action, status))
            db.execute("DELETE FROM history WHERE rowid NOT IN (SELECT rowid FROM history ORDER BY rowid DESC LIMIT 500)")

    def history(self, root):
        with self.open() as db:
            return db.execute("SELECT stamp,series,action,outcome FROM history WHERE project=? ORDER BY rowid DESC LIMIT 50",
                              (str(root),)).fetchall()


def rules_version():
    """Invalidate results when the package, rule implementation or interpreter changes."""
    import hashlib
    import sys
    from importlib.metadata import version, PackageNotFoundError
    try:
        release = version("odoo-dev-toolkit")
    except PackageNotFoundError:
        release = "source"
    digest = hashlib.sha256(f"{release}:{sys.version_info[:2]}".encode())
    package = Path(__file__).parent
    for path in sorted([*package.glob("*.py"), *(package / "operations").glob("*.py")]):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def incremental(folder, version, store):
    """Recheck changed addons, dependencies and reverse consumers. Never used by release gates."""
    scan = inspect_project(folder, _review=True)
    if scan["problems"] or scan["duplicate_names"] or not scan["addons"]:
        raise ValueError("Inventario incompleto o ambiguo. Ejecuta una revisión completa.")
    key = f"checks-v2:{version}:{folder}"
    engine = rules_version()
    saved = store.get(key, {})
    old = saved.get("modules", {}) if saved.get("engine") == engine else {}
    addons = {a["name"]: a for a in scan["addons"]}
    hashes = {name: tree_hash(folder / a["path"]) for name, a in addons.items()}
    changed = {name for name, digest in hashes.items() if old.get(name, {}).get("hash") != digest}
    removed = set(old) - set(addons)
    affected = changed | removed
    while True:
        more = {name for name, a in addons.items() if affected.intersection(a["depends"])}
        if more <= affected:
            break
        affected |= more
    pending = list(affected & addons.keys())
    while pending:
        for dep in addons[pending.pop()]["depends"]:
            if dep in addons and dep not in affected:
                affected.add(dep)
                pending.append(dep)
    results, lines = {}, []
    for name, addon in addons.items():
        if name not in affected:
            results[name] = old[name]
            continue
        path = folder / addon["path"]
        check = review_project(path, version)
        if hashes[name] != tree_hash(path):
            raise ValueError("El módulo cambió durante la lectura. Repite la revisión.")
        results[name] = {"hash": hashes[name], "errors": check["errors"], "warnings": check["warnings"]}
        lines.extend(f"{name} · {f['message']}" for f in check["findings"][:5])
    store.put(key, {"engine": engine, "modules": results})
    return {"checked": sorted(affected & addons.keys()), "removed": sorted(removed),
            "cached": len(addons.keys() - affected), "errors": sum(r["errors"] for r in results.values()),
            "warnings": sum(r["warnings"] for r in results.values()), "details": lines}
