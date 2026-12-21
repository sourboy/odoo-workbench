"""Read local project evidence. Do not import addons, render Compose or query a DB."""
import ast
from collections import Counter
from graphlib import CycleError, TopologicalSorter
import os
from pathlib import Path
import re

from defusedxml import ElementTree

from .checksums import SKIP

MAX_FILE_BYTES = 2_000_000
MODULE = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]*")


def read_source(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular local file")
    with path.open("rb") as handle:
        data = handle.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("File too large")
    return data.decode("utf-8-sig")


def manifest(path):
    data = ast.literal_eval(read_source(path))
    if not isinstance(data, dict):
        raise ValueError("Expected a literal manifest")
    deps = data.get("depends", [])
    if not isinstance(deps, (list, tuple)) or any(not isinstance(d, str) or not MODULE.fullmatch(d) for d in deps):
        raise ValueError("Invalid dependency list")
    version = str(data.get("version", ""))
    match = re.match(r"^(\d{2}\.\d+)(?:\.|$)", version)
    return {"depends": list(deps), "series_hint": match[1] if match else None,
            "installable": data.get("installable", True) is True}


def checkout_series(path):
    for stmt in ast.parse(read_source(path)).body:
        if isinstance(stmt, ast.Assign) and isinstance(stmt.value, ast.Tuple) and any(
            isinstance(t, ast.Name) and t.id == "version_info" for t in stmt.targets
        ):
            major, minor = (ast.literal_eval(node) for node in stmt.value.elts[:2])
            if type(major) is int and type(minor) is int:
                return f"{major}.{minor}"
    raise ValueError("No literal series in release.py")


def _symbols(folder, problems):
    """Collect literal technical identifiers only. No Python imports or business values."""
    models, views = [], []
    for file in sorted(folder.rglob("*")):
        if file.suffix not in {".py", ".xml"} or not file.is_file():
            continue
        relative = file.relative_to(folder)
        if any(part.startswith(".") or part in SKIP for part in relative.parts):
            continue
        try:
            if file.suffix == ".xml":
                document = ElementTree.fromstring(read_source(file), forbid_dtd=True)
                views.extend(record.get("id") for record in document.iter("record")
                             if record.get("model") == "ir.ui.view" and record.get("id"))
                continue
            for node in ast.parse(read_source(file)).body:
                if not isinstance(node, ast.ClassDef):
                    continue
                identifiers, fields = {}, []
                for stmt in node.body:
                    if not isinstance(stmt, ast.Assign) or not isinstance(stmt.targets[0], ast.Name):
                        continue
                    key = stmt.targets[0].id
                    if key in {"_name", "_inherit"}:
                        value = ast.literal_eval(stmt.value)
                        names = [value] if isinstance(value, str) else value
                        if isinstance(names, (list, tuple)) and all(isinstance(v, str) for v in names):
                            identifiers[key] = names
                    if isinstance(stmt.value, ast.Call) and isinstance(stmt.value.func, ast.Attribute):
                        parent = stmt.value.func.value
                        if isinstance(parent, ast.Name) and parent.id == "fields":
                            fields.append(key)
                if identifiers:
                    models.append({**identifiers, "fields": fields, "file": relative.as_posix()})
        except (ValueError, OSError, SyntaxError, RecursionError, ElementTree.ParseError):
            problems.append(f"{folder.name}/{relative}: incomplete symbol analysis")
    return {"models": models, "views": views}


def inspect_project(root: Path, *, full=False, _review=False) -> dict:
    root = root.expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Provide an Odoo project or addon directory.")
    addons, evidence, infrastructure, problems = [], [], [], []
    def unreadable(exc):
        problems.append("unreadable_directory")

    for count, (folder, dirs, files) in enumerate(os.walk(root, onerror=unreadable)):
        if count >= 20000 or len(addons) >= 2000:
            problems.append("scan_limit_reached")
            break
        current = Path(folder)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP
                         and not (current / d).is_symlink())
        relative = current.relative_to(root)
        if "__manifest__.py" in files:
            dirs.clear()
            try:
                info = manifest(current / "__manifest__.py")
            except (OSError, SyntaxError, ValueError, RecursionError):
                problems.append(f"{relative}: invalid or unreadable manifest")
                continue
            if full:
                info.update(_symbols(current, problems))
            addons.append({"name": current.name, "path": relative.as_posix(), **info})
            continue
        if current.name == "odoo" and "release.py" in files:
            try:
                evidence.append({"path": (relative / "release.py").as_posix(),
                                 "series": checkout_series(current / "release.py")})
            except (SyntaxError, ValueError, OSError, RecursionError):
                problems.append(f"{relative}: unresolved checkout version")
        for filename in sorted(files):
            if not re.fullmatch(r"(?:.*compose.*\.ya?ml|dockerfile(?:[._-].*)?|odoo\.conf)", filename, re.I):
                continue
            path = current / filename
            try:
                text = read_source(path)
            except (OSError, ValueError):
                problems.append(f"{relative / filename}: unreadable infrastructure file")
                continue
            services = sorted(set(re.findall(r"\b(odoo|postgres(?:ql)?|clickhouse|redis|pgbouncer)\b", text.lower())))
            infrastructure.append({"path": (relative / filename).as_posix(), "signals": services})

    names = Counter(a["name"] for a in addons)
    duplicates = sorted(n for n, quantity in names.items() if quantity > 1)
    external = sorted({dep for a in addons for dep in a["depends"] if dep not in names})
    graph = {a["name"]: [d for d in a["depends"] if d in names] for a in addons}
    try:
        order = list(TopologicalSorter(graph).static_order()) if not duplicates else []
    except CycleError as exc:
        order = []
        problems.append("local dependency cycle: " + " -> ".join(exc.args[1]))
    hints = sorted({a["series_hint"] for a in addons if a["series_hint"]})
    versions = set(hints) | {item["series"] for item in evidence}
    result = {"scope": "local files only", "runtime_version": None, "installed_addons": None,
            "checkout": evidence, "manifest_hints": hints, "mixed_series": len(versions) > 1,
            "addon_count": len(addons), "addons": addons, "duplicate_names": duplicates,
            "local_dependency_order": order, "dependencies_outside_scan": external,
            "infrastructure": infrastructure, "problems": problems}
    if not full and not _review and len(addons) > 12:
        result["addons"] = addons[:12]
        result["omitted_addons"] = len(addons) - 12
        result.pop("local_dependency_order")
        result["dependencies_outside_scan_count"] = len(external)
        result.pop("dependencies_outside_scan")
    return result
