"""Original offline OCA-aligned style and maintainability checks for Odoo addons."""
from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path

from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException

from .addon_walk import addon_sources
from .guidance import major_version
from .native import field_type, model_info

KNOWN_LICENSES = {
    "LGPL-3", "AGPL-3", "GPL-3", "GPL-2", "OEEL-1", "OPL-1",
    "MIT", "BSD-3-Clause", "BSD-2-Clause", "Apache-2.0",
    "Other proprietary", "Other OSI approved licence",
}
PLACEHOLDER_AUTHORS = {"my company", "your company", "company name", "example"}
EAGER_DEFAULT_FUNCS = {
    "fields.Date.today", "fields.Date.context_today",
    "fields.Datetime.now", "datetime.now", "datetime.utcnow", "date.today",
}


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _dotted(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""


def _check_manifest(text: str, add) -> None:
    try:
        data = ast.literal_eval(text)
    except (SyntaxError, ValueError, RecursionError):
        add("style.manifest.literal", "error", None, "El manifiesto debe ser un diccionario literal válido.")
        return
    if not isinstance(data, dict):
        add("style.manifest.literal", "error", None, "El manifiesto debe ser un diccionario literal válido.")
        return

    lic = data.get("license")
    if not isinstance(lic, str) or lic.strip() not in KNOWN_LICENSES:
        add("style.manifest.license", "warning", None,
            "Declarar una licencia explícita reconocida (por ejemplo LGPL-3, AGPL-3 u OEEL-1).")

    author = str(data.get("author", "")).strip()
    if not author or author.lower() in PLACEHOLDER_AUTHORS:
        add("style.manifest.author", "warning", None,
            "Completar el campo 'author' del manifiesto con un responsable real.")

    for key, rule in (("depends", "style.manifest.depends_duplicate"),
                      ("data", "style.manifest.data_duplicate"),
                      ("demo", "style.manifest.data_duplicate")):
        items = data.get(key)
        if isinstance(items, (list, tuple)):
            dupes = [item for item, count in Counter(items).items() if count > 1]
            if dupes:
                add(rule, "warning", None, f"Entradas duplicadas en '{key}': {', '.join(map(str, dupes))}.")


def _is_dynamic_translation(expr: ast.AST) -> bool:
    if isinstance(expr, ast.JoinedStr):
        return True
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, (ast.Mod, ast.Add)):
        return True
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute) and expr.func.attr == "format":
        return True
    return False


def _has_decorator(fn: ast.FunctionDef, target: str) -> bool:
    for dec in fn.decorator_list:
        name = _dotted(dec.func if isinstance(dec, ast.Call) else dec)
        if name == target or name.endswith("." + target):
            return True
    return False


def _check_python(text: str, major: int, add, test_file: bool) -> None:
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if major >= 19 and not test_file:
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("odoo.osv"):
                add("style.py.osv_import", "warning", node.lineno,
                    "odoo.osv está deprecado en Odoo 19 y retirado en 20; usar odoo.fields.Domain.")
            elif isinstance(node, ast.Import) and any(a.name.startswith("odoo.osv") for a in node.names):
                add("style.py.osv_import", "warning", node.lineno,
                    "odoo.osv está deprecado en Odoo 19 y retirado en 20; usar odoo.fields.Domain.")

        if isinstance(node, ast.ExceptHandler) and not test_file:
            if node.type is None:
                add("style.py.bare_except", "error", node.lineno,
                    "Evitar 'except:' sin tipo de excepción; captura errores concretos.")
            elif len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                add("style.py.except_pass", "warning", node.lineno,
                    "Evitar silenciar excepciones con 'pass'; registrar o propagar según el contrato.")

        if isinstance(node, ast.Call) and not test_file:
            if isinstance(node.func, ast.Name):
                if node.func.id == "print":
                    add("style.py.print", "warning", node.lineno,
                        "Usar _logger = logging.getLogger(__name__) en lugar de print().")
                elif node.func.id in {"_", "_lt"} and node.args and _is_dynamic_translation(node.args[0]):
                    add("style.py.translation_format", "error", node.lineno,
                        "Pasar un literal estático a _() (ej. _('Total: %s', val)); f-strings o .format() rompen el .pot.")
            elif isinstance(node.func, ast.Attribute):
                owner = _dotted(node.func.value)
                if node.func.attr == "rollback" and owner.split(".")[-1] in {"cr", "_cr", "cursor"}:
                    add("style.py.cr_rollback", "warning", node.lineno,
                        "Evitar cr.rollback() manual en modelos; usar with self.env.cr.savepoint().")

        if isinstance(node, ast.ClassDef) and not test_file:
            bases = {_dotted(b) for b in node.bases}
            is_odoo_model = any(b.endswith((".Model", ".TransientModel", ".AbstractModel")) for b in bases)
            if not is_odoo_model:
                continue
            name, parents, _ = model_info(node)
            attrs = {
                s.targets[0].id: s.value
                for s in node.body
                if isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)
            }
            if "_name" in attrs and name and name not in parents and "_description" not in attrs:
                add("style.py.model_description", "warning", node.lineno,
                    f"El modelo '{name}' debe declarar _description para auditoría y metadatos ORM.")
            for stmt in node.body:
                if isinstance(stmt, ast.Assign) and field_type(stmt.value):
                    for kw in stmt.value.keywords:
                        if kw.arg == "default" and isinstance(kw.value, ast.Call):
                            called = _dotted(kw.value.func)
                            if called in EAGER_DEFAULT_FUNCS:
                                add("style.py.default_call", "error", kw.value.lineno,
                                    f"No invocar {called}() al definir el campo: congela la fecha de arranque. Pasar la referencia sin paréntesis o lambda.")
                if isinstance(stmt, ast.FunctionDef) and stmt.name == "create":
                    if not _has_decorator(stmt, "model_create_multi"):
                        add("style.py.create_multi", "warning", stmt.lineno,
                            "Decorar create() con @api.model_create_multi para soportar creación por lotes.")


def _check_xml(text: str, seen_ids: dict[str, str], filename: str, add) -> None:
    try:
        root = ET.fromstring(text, forbid_dtd=True)
    except (DefusedXmlException, ET.ParseError):
        return

    if root.tag == "odoo":
        for child in root:
            if child.tag == "data":
                add("style.xml.deprecated_data_tag", "warning", None,
                    "Etiqueta <data> redundante dentro de <odoo>; usar <odoo noupdate=\"1\"> directamente.")

    for elem in root.iter():
        if elem.tag in {"record", "template", "menuitem"}:
            xml_id = (elem.get("id") or "").strip()
            if xml_id:
                if xml_id in seen_ids:
                    add("style.xml.duplicate_id", "error", None,
                        f"XML ID '{xml_id}' duplicado dentro del mismo addon (ya definido en {seen_ids[xml_id]}).")
                else:
                    seen_ids[xml_id] = filename

        if elem.tag == "xpath":
            expr = elem.get("expr") or ""
            pos = (elem.get("position") or "").strip()
            if "@string" in expr:
                add("style.xml.xpath_string", "warning", None,
                    "Evitar XPath por @string traducible; usar atributos técnicos estables (@name o @id).")
            if pos == "replace":
                add("style.xml.xpath_replace", "warning", None,
                    "position='replace' puede romper vistas heredadas posteriores; preferir invisible= o attributes.")

        if elem.tag == "record" and elem.get("model") == "ir.ui.view":
            for field in elem.findall("field"):
                if field.get("name") == "arch" and not list(field) and not (field.text or "").strip():
                    add("style.xml.empty_arch", "warning", None,
                        "Vista ir.ui.view con campo arch vacío.")


def style_review(root: Path, version: str) -> dict:
    """Run offline OCA-aligned Python, XML and manifest conventions review."""
    major = major_version(version)
    findings: list[dict] = []
    scanned = 0
    seen_ids_by_addon: dict[str, dict[str, str]] = {}
    current_file = "."

    def add(rule: str, severity: str, line: int | None, message: str) -> None:
        findings.append(dict(rule=rule, severity=severity, file=current_file, line=line, message=message))

    try:
        for addon_info, filename, text in addon_sources(root, version, {".py", ".xml"}):
            scanned += 1
            current_file = filename
            addon_key = addon_info["name"] if isinstance(addon_info, dict) else str(addon_info)
            name = Path(filename).name
            is_test = "tests" in Path(filename).parts
            try:
                if name == "__manifest__.py":
                    _check_manifest(text, add)
                elif filename.endswith(".py"):
                    _check_python(text, major, add, is_test)
                elif filename.endswith(".xml"):
                    seen = seen_ids_by_addon.setdefault(addon_key, {})
                    _check_xml(text, seen, filename, add)
            except (SyntaxError, ValueError, RecursionError):
                add("style.parse_error", "error", None, "No se pudo analizar el archivo completo.")
    except (OSError, ValueError, RecursionError, RuntimeError):
        current_file = "."
        add("control.incomplete", "error", None,
            "Revisar serie, manifiestos, límites, enlaces y permisos de lectura.")

    errors = sum(f["severity"] == "error" for f in findings)
    return {
        "ok": not errors,
        "series": f"{major}.0",
        "scope": "static-oca-style",
        "files": scanned,
        "findings": findings,
        "errors": errors,
        "warnings": len(findings) - errors,
        "runtime_validation": "not-run",
    }
