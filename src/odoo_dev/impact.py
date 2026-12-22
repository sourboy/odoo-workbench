"""Compare two local addon trees without loading Odoo or importing application code."""
import ast
from collections import defaultdict, deque
from dataclasses import dataclass, field
import hashlib
import os
from pathlib import Path
import re

from defusedxml import ElementTree

from .guidance import major_version
from .inventory import MODULE, SKIP, inspect_project, read_source

SUFFIXES = {".py", ".xml", ".csv", ".sql", ".js", ".ts", ".scss", ".less", ".css", ".json", ".yaml", ".yml"}
MAX_FILES = 100_000
MAX_BYTES = 256_000_000
_IDENTIFIER = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*")
# A symbol is (kind, model or module, name). Keep values private, e.g. method defaults.
Symbol = tuple[str, str, str]


@dataclass
class Addon:
    path: str
    depends: list[str]
    installable: bool
    files: dict[str, str] = field(default_factory=dict)
    definitions: dict[Symbol, tuple[str, str | bytes, bytes]] = field(default_factory=dict)
    reports: set[str] = field(default_factory=set)


def _fingerprint(node):
    return hashlib.sha256(ast.dump(node).encode()).digest()


def _python(addon, filename, text):
    for cls in ast.parse(text).body:
        if not isinstance(cls, ast.ClassDef):
            continue
        assignments = {stmt.targets[0].id: stmt.value for stmt in cls.body
                       if isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name)}
        name = assignments.get("_name")
        inherit = assignments.get("_inherit")
        target = name if name is not None else inherit
        if isinstance(target, (ast.Tuple, ast.List)) and len(target.elts) == 1:
            target = target.elts[0]
        if not isinstance(target, ast.Constant) or not isinstance(target.value, str):
            continue
        model = target.value
        if not _IDENTIFIER.fullmatch(model):
            continue
        if name is not None:
            addon.definitions["model", "", model] = (filename, "", _fingerprint(cls))
        for key, value in assignments.items():
            if (isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute)
                    and isinstance(value.func.value, ast.Name) and value.func.value.id == "fields"):
                addon.definitions["field", model, key] = (filename, value.func.attr, _fingerprint(value))
        for method in cls.body:
            if isinstance(method, ast.FunctionDef):
                addon.definitions["method", model, method.name] = (
                    filename, _fingerprint(method.args), _fingerprint(method))
                if method.name in {"generate_xlsx_report", "_get_report_values"}:
                    addon.reports.add(filename)


def _xml(addon, name, filename, text):
    doc = ElementTree.fromstring(text, forbid_dtd=True)
    for elem in doc.iter():
        if elem.get("model") == "ir.actions.report" or elem.tag in {"report", "template"}:
            addon.reports.add(filename)
        key = elem.get("id", "")
        if elem.tag not in {"record", "template", "menuitem", "report", "act_window"}:
            continue
        key = key.removeprefix(name + ".")
        if MODULE.fullmatch(key):
            addon.definitions["xmlid", name, key] = (
                filename, elem.get("model", elem.tag), hashlib.sha256(ElementTree.tostring(elem)).digest())


def _snapshot(root, series):
    scan = inspect_project(root, _review=True)
    if scan["duplicate_names"] or scan["problems"]:
        raise ValueError(f"Incomplete inventory: {scan['problems'] or scan['duplicate_names']}")
    if any(entry["series"] != series for entry in scan["checkout"]):
        raise ValueError(f"Checkout does not match {series}.")
    result = {}
    count = size = 0
    for meta in scan["addons"]:
        name = meta["name"]
        if not MODULE.fullmatch(name) or meta["series_hint"] not in {series, None}:
            raise ValueError(f"Check technical name and series of {name} for {series}.")
        addon = result[name] = Addon(meta["path"], meta["depends"], meta["installable"])
        folder = root / addon.path
        for directory, dirs, files in os.walk(folder, onerror=_unreadable):
            dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.startswith("."))
            if any((Path(directory) / d).is_symlink() for d in dirs):
                raise ValueError(f"Symlink inside addon {name}. Use regular local sources.")
            for f in sorted(files):
                path = Path(directory) / f
                if f.startswith(".") or path.suffix.lower() not in SUFFIXES:
                    continue
                filename = path.relative_to(root).as_posix()
                if not filename.isprintable():
                    raise ValueError("Unexpected control character in addon path.")
                count += 1
                size += path.lstat().st_size
                if count > MAX_FILES or size > MAX_BYTES:
                    raise ValueError("Impact scan too large. Select a narrower addon tree.")
                try:
                    text = read_source(path)
                    addon.files[filename] = hashlib.sha256(text.encode()).hexdigest()
                    if path.suffix == ".py":
                        _python(addon, filename, text)
                    elif path.suffix == ".xml":
                        _xml(addon, name, filename, text)
                    elif path.suffix == ".sql":
                        addon.reports.add(filename)
                except (ValueError, OSError, SyntaxError, RecursionError, ElementTree.ParseError) as exc:
                    raise ValueError(f"Cannot analyse {filename} ({type(exc).__name__}).") from exc
    return result


def _unreadable(exc):
    raise ValueError("Cannot inspect an addon directory.") from exc


def _changes(before, after):
    changes, contracts = {}, []
    empty = Addon("", [], False)
    for name in sorted(before.keys() | after.keys()):
        old, new = before.get(name, empty), after.get(name, empty)
        files = sorted(f for f in old.files.keys() | new.files.keys() if old.files.get(f) != new.files.get(f))
        if not files:
            continue
        changes[name] = {"status": "added" if name not in before else "removed" if name not in after else "modified",
                         "files": files}
        for key, (filename, signature, digest) in sorted(old.definitions.items()):
            current = new.definitions.get(key)
            if current and current[1:] == (signature, digest):
                continue
            kind, owner, symbol = key
            change = "removed" if not current else "signature_or_type" if current[1] != signature else "definition"
            contracts.append({"addon": name, "kind": kind, "owner": owner, "name": symbol,
                              "change": change, "before_file": filename})
    return changes, contracts


def _matches(filename, text, index):
    """Yield at most one location per affected symbol in this file."""
    seen = set()
    for number, line in enumerate(text.splitlines(), 1):
        for match in _IDENTIFIER.finditer(line):
            token = match[0]
            # doc.field, schema.table, module.xmlid, self.env['model.name']
            terms = dict.fromkeys([token, *token.split(".")]) if "." in token else (token,)
            for term in terms:
                for item in index.get(term, ()):
                    key = (item["addon"], item["kind"], item["owner"], item["name"])
                    if key in seen:
                        continue
                    if item["kind"] in {"method", "field"}:
                        if filename.endswith(".py") and re.match(r"^\s*(?:def\s+"
                                + re.escape(term) + r"\s*\(|" + re.escape(term) + r"\s*=\s*fields\.)", line):
                            continue
                        if term == token and filename.endswith(".xml") and line.startswith("=", match.end()):
                            continue
                    seen.add(key)
                    yield number, item


_XML_VIEW_MODEL = re.compile(r"""<field\s+name=["']model["']\s*>\s*([a-z0-9_.]+)\s*</field>""")


def _xml_view_models(text: str) -> set[str]:
    return set(_XML_VIEW_MODEL.findall(text))


def _references(root, after, contracts):
    """Look for literal uses of at-risk names. Never return a source line or literal values."""
    index = defaultdict(list)
    for item in contracts:
        kind, owner, name = item["kind"], item["owner"], item["name"]
        # Framework-wide spellings alone give little evidence about the receiver.
        if item["change"] == "definition" and name in {
            "create", "write", "unlink", "copy", "read", "name", "company_id", "active", "display_name",
        }:
            continue
        index[f"{owner}.{name}" if kind == "xmlid" else name].append(item)
        if kind == "model":
            index[name.replace(".", "_")].append(item)
    if not index:
        return []
    hits = []
    for consumer, addon in after.items():
        for filename in addon.files:
            if filename.endswith("/__manifest__.py") or filename == "__manifest__.py":
                continue
            text = read_source(root / filename)
            if hashlib.sha256(text.encode()).hexdigest() != addon.files[filename]:
                raise ValueError(f"File changed during analysis: {filename}. Retry.")
            view_models = _xml_view_models(text) if filename.endswith(".xml") else set()
            for line_no, item in _matches(filename, text, index):
                if consumer == item["addon"] and item["change"] == "definition":
                    continue
                # Avoid attributing a field name inside an XML view of an unrelated model
                # in an independent addon that does not reference the provider model.
                if (
                    filename.endswith(".xml")
                    and item["kind"] == "field"
                    and item["owner"]
                    and view_models
                    and item["owner"] not in view_models
                    and item["owner"] not in text
                    and consumer != item["addon"]
                    and item["addon"] not in addon.depends
                ):
                    continue
                hits.append({"consumer": consumer, "file": filename, "line": line_no,
                             "provider": item["addon"], "kind": item["kind"],
                             "symbol": ".".join(filter(None, (item["owner"], item["name"]))),
                             "change": item["change"], "evidence": "literal_candidate"})
                if len(hits) > 10_000:
                    raise ValueError("Too many candidate references. Narrow the selected tree.")
    return hits


def _affected(before, after, changes, hits):
    reverse = defaultdict(set)
    for tree in (before, after):
        for name, addon in tree.items():
            for provider in addon.depends:
                reverse[provider].add(name)
    for hit in hits:
        reverse[hit["provider"]].add(hit["consumer"])
    chains = {name: [name] for name in changes}
    pending = deque(chains)
    while pending:
        name = pending.popleft()
        for consumer in sorted(reverse[name]):
            if consumer not in chains:
                chains[consumer] = [*chains[name], consumer]
                pending.append(consumer)
    return chains


def _closure(tree, targets):
    selected = set(targets)
    pending = list(targets)
    while pending:
        for dep in tree[pending.pop()].depends:
            if dep in tree and dep not in selected:
                selected.add(dep)
                pending.append(dep)
    return selected


def analyze_changes(root: Path, previous: Path, version: str, *, strict=False, run=False, previous_version="") -> dict:
    """Compare previous and candidate source directories. Only the CLI may opt in to execution."""
    series = f"{major_version(version)}.0"
    root, previous = (p.expanduser().resolve() for p in (root, previous))
    if root.is_relative_to(previous) or previous.is_relative_to(root):
        raise ValueError("Compare two independent directories, outside one another.")
    old_series = f"{major_version(previous_version)}.0" if previous_version else series
    if run and old_series != series:
        raise ValueError("A migration needs a separate upgrade rehearsal on the previous database.")
    before, after = _snapshot(previous, old_series), _snapshot(root, series)
    if not before and not after:
        raise ValueError("No readable Odoo addons in either tree.")
    changes, contracts = _changes(before, after)
    hits = _references(root, after, contracts)
    chains = _affected(before, after, changes, hits)
    targets = [name for name in chains if name in after]
    selected = _closure(after, targets)
    external = sorted({dep for name in selected for dep in after[name].depends if dep not in after})
    errors = [f"{n} aún requiere el módulo eliminado {d}" for n in sorted(selected)
              for d in after[n].depends if d in before and d not in after]
    errors.extend(f"{n} está deshabilitado" for n in sorted(selected) if not after[n].installable)
    warnings = []
    for name in targets:
        files = {Path(f).relative_to(after[name].path) for f in after[name].files}
        if Path("tests/__init__.py") not in files or not any(f.match("tests/test_*.py") for f in files):
            warnings.append(f"{name} carece de la estructura esperada de pruebas")
    if any(hit["change"] != "definition" for hit in hits):
        warnings.append("Revisar las referencias a nombres retirados o con cambio de firma o tipo.")
    if before.keys() - after.keys():
        warnings.append("Se retiró un módulo. Verificar desinstalación, migración y consumidores externos.")
    result = {"series": series, "scope": "local addon sources", "changes": changes,
              "contracts": contracts, "references": hits, "impact_chains": chains,
              "test_addons": targets, "support_addons": sorted(selected - set(targets)),
              "report_candidates": {n: sorted(after[n].reports) for n in targets if after[n].reports},
              "dependencies_outside_scan": external, "errors": errors, "warnings": warnings,
              "ok": not errors and not (strict and warnings), "runtime_validation": "not-run",
              "release_status": "requires_project_validation"}
    if run and not targets:
        errors.append("No se seleccionaron módulos actuales para ejecutar pruebas.")
        result["ok"] = False
    if run and not errors:
        from .lab import test_addon
        results = []
        for name in targets:
            dependencies = [root / after[d].path for d in sorted(selected - {name})]
            check = test_addon(root / after[name].path, series, dependencies, run=True,
                               coinstall=[n for n in targets if n != name])
            results.append(check)
        passed = all(r["ok"] for r in results)
        status = "passed" if passed else "failed"
        if all(r.get("runtime_validation") == "not-run" for r in results):
            status = "not-run"
        result.update(results=results, ok=result["ok"] and passed, runtime_validation=status)
    return result
