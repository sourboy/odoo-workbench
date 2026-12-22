"""Read-only static addon checks. Does not import the inspected addon."""
import ast
import csv
import io
from pathlib import Path, PurePosixPath
import re

from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException

from .guidance import major_version
from .inventory import MAX_FILE_BYTES

CHECKED_SUFFIXES = {".py", ".xml", ".csv"}

_BASE_MODEL_FIELDS = {
    "id", "create_date", "create_uid", "write_date", "write_uid",
    "display_name", "name", "active",
}
_MIXIN_FIELDS = {
    "mail.thread": {
        "message_ids", "message_follower_ids", "message_partner_ids",
        "message_main_attachment_id", "website_message_ids", "message_has_error",
        "message_needaction", "message_is_follower", "message_attachment_count",
        "has_message", "rating_ids",
    },
    "mail.activity.mixin": {
        "activity_ids", "activity_state", "activity_summary", "activity_type_id",
        "activity_user_id", "activity_date_deadline", "my_activity_date_deadline",
        "activity_exception_decoration", "activity_exception_icon",
    },
    "image.mixin": {"image_1920", "image_1024", "image_512", "image_256", "image_128"},
    "avatar.mixin": {"image_1920", "image_1024", "image_512", "image_256", "image_128",
                     "avatar_1920", "avatar_1024", "avatar_512", "avatar_256", "avatar_128"},
    "portal.mixin": {"access_url", "access_token", "access_warning"},
    "utm.mixin": {"campaign_id", "medium_id", "source_id"},
}


def _top_level_view_fields(arch) -> list[str]:
    """Collect field names referenced directly on the view's own model (skipping nested o2m subviews)."""
    names: list[str] = []

    def walk(elem) -> None:
        if elem.tag == "field":
            fname = (elem.get("name") or "").strip()
            if fname and "." not in fname:
                names.append(fname)
            # Do not descend into nested <list>/<form>/<kanban> subviews of relational fields.
            return
        for child in elem:
            walk(child)

    for child in arch:
        walk(child)
    return names


def _find_xml_field_line(source: str, field_name: str) -> int | None:
    pattern = re.compile(rf"""<field\b[^>]*\bname\s*=\s*["']{re.escape(field_name)}["']""")
    for lineno, line in enumerate(source.splitlines(), 1):
        if pattern.search(line):
            return lineno
    return None


def validate_addon(root: Path, version: str) -> dict:
    major = major_version(version)
    root = root.expanduser().resolve()
    findings = []

    def report(file, rule, message, line=None, severity="error"):
        findings.append(dict(file=str(file), line=line, rule=rule, severity=severity, message=message))

    def read(path):
        relative = path.relative_to(root)
        if not path.resolve().is_relative_to(root):
            report(relative, "path.boundary", "File resolves outside addon.")
            return None
        try:
            with path.open("rb") as handle:
                raw = handle.read(MAX_FILE_BYTES + 1)
            if len(raw) > MAX_FILE_BYTES:
                report(relative, "file.size", "File exceeds static check size limit.")
                return None
            return raw.decode("utf-8-sig")
        except (OSError, UnicodeError):
            report(relative, "file.read", "File is missing or is not readable UTF-8.")
            return None

    def parse_python(path, source):
        try:
            return ast.parse(source)
        except SyntaxError as exc:
            report(path.relative_to(root), "python.syntax", exc.msg, exc.lineno)
            return None

    manifest_path = root / "__manifest__.py"
    if not manifest_path.is_file():
        raise ValueError("Provide an addon directory containing __manifest__.py.")
    source = read(manifest_path)
    manifest = None
    if source is not None:
        try:
            manifest = ast.literal_eval(source)
            if not isinstance(manifest, dict):
                raise ValueError
        except (SyntaxError, ValueError, RecursionError):
            manifest = None
            report("__manifest__.py", "manifest.literal", "Manifest must be a literal dictionary.")

    loaded = []
    if manifest is not None:
        declared = str(manifest.get("version", ""))
        if not declared.startswith(f"{major}.0.") and declared != f"{major}.0":
            report("__manifest__.py", "manifest.series",
                   "Verify version prefix against the target series (generic versions can be valid).", severity="warning")
        for key in ("data", "demo"):
            entries = manifest.get(key, [])
            if not isinstance(entries, (list, tuple)) or not all(isinstance(entry, str) for entry in entries):
                report("__manifest__.py", "manifest.entries", f"{key} must contain file paths.")
                continue
            for entry in entries:
                path = root / entry
                if PurePosixPath(entry).is_absolute() or ".." in PurePosixPath(entry).parts or not path.resolve().is_relative_to(root):
                    report("__manifest__.py", "manifest.path", f"{key} contains a path outside the addon.")
                elif not path.is_file():
                    report("__manifest__.py", "manifest.missing", f"Missing {key} file: {entry}")
                else:
                    loaded.append(path)

    from .native import field_type, model_info
    from .ux import view_warnings
    declared_fields = {}
    required_readonly = set()
    local_defined_models = set()
    local_model_parents = {}
    local_model_delegates = set()
    xml_docs = {}
    xml_sources = {}
    models = set()
    acl_models = set()
    checked = set()
    for path in sorted(set(loaded) | set(root.rglob("*"))):
        if path == manifest_path or path.suffix not in CHECKED_SUFFIXES or not path.is_file():
            continue
        relative = path.relative_to(root)
        if any(part.startswith(".") or part == "__pycache__" for part in relative.parts):
            continue
        source = read(path)
        if source is None:
            continue
        checked.add(relative)
        if path.suffix == ".py":
            tree = parse_python(path, source)
            if tree is None:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and "tests" not in relative.parts:
                    owner = node.func.value
                    cursor = ((isinstance(owner, ast.Attribute) and owner.attr in {"cr", "_cr"})
                              or (isinstance(owner, ast.Name) and owner.id in {"cr", "cursor"}))
                    if cursor and node.func.attr in {"execute", "executemany"} and node.args:
                        query = node.args[0]
                        if (isinstance(query, ast.JoinedStr)
                                or isinstance(query, ast.BinOp) and isinstance(query.op, (ast.Mod, ast.Add))
                                or isinstance(query, ast.Call) and isinstance(query.func, ast.Attribute)
                                and query.func.attr == "format"):
                            report(relative, "sql.dynamic", "Review SQL parameters and identifier quoting before executing dynamic SQL.", node.lineno, "warning")
                    if cursor and node.func.attr == "commit":
                        report(relative, "transaction.commit", "Confirm cursor ownership and transaction boundaries.", node.lineno, "warning")
                    if node.func.attr == "sudo" and not node.args and not node.keywords:
                        report(relative, "security.sudo", "Verify access, record scope and company before elevation.", node.lineno, "warning")
                if isinstance(node, ast.ClassDef):
                    owner, parents, delegates = model_info(node)
                    # Transient wizards often open a record already created by the action.
                    persistent = any(ast.unparse(base) == "models.Model" for base in node.bases)
                    has_explicit_name = any(
                        isinstance(s, ast.Assign)
                        and any(isinstance(t, ast.Name) and t.id == "_name" for t in s.targets)
                        for s in node.body
                    )
                    if owner and "tests" not in relative.parts:
                        if has_explicit_name:
                            local_defined_models.add(owner)
                        local_model_parents.setdefault(owner, set()).update(parents)
                        if delegates:
                            local_model_delegates.add(owner)
                    for stmt in node.body:
                        if (owner and isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name)
                                and "tests" not in relative.parts and field_type(stmt.value)):
                            kind = field_type(stmt.value).lower()
                            declared_fields[owner, stmt.targets[0].id] = {"image": "binary"}.get(kind, kind)
                            options = {kw.arg: kw.value for kw in stmt.value.keywords}
                            if (persistent and all(isinstance(options.get(k), ast.Constant) and options[k].value is True
                                    for k in ("readonly", "required"))
                                    and not {"default", "compute", "related"} & options.keys()):
                                required_readonly.add((owner, stmt.targets[0].id))
                        if not isinstance(stmt, ast.Assign) or not any(isinstance(t, ast.Name) and t.id == "_name" for t in stmt.targets):
                            continue
                        if (isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str)
                                and any(ast.unparse(base).endswith(".Model") for base in node.bases)):
                            models.add("model_" + stmt.value.value.replace(".", "_"))
                if major >= 18 and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "name_get":
                    report(relative, "python.name_get", "Check whether this overrides Odoo name_get. Use _compute_display_name on these series.", node.lineno, "warning")
                if major >= 19 and isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) and node.id == "_sql_constraints":
                    report(relative, "python.constraints", "Odoo 19+ model constraints use models.Constraint.", node.lineno, "warning")
        elif path.suffix == ".xml":
            try:
                xml_docs[path] = ET.fromstring(source, forbid_dtd=True)
                xml_sources[path] = source
            except DefusedXmlException:
                report(relative, "xml.unsafe", "DTDs and entity declarations are forbidden in addon XML.")
                continue
            except ET.ParseError as exc:
                report(relative, "xml.syntax", str(exc), exc.position[0])
                continue
            for record in xml_docs[path].iter("record"):
                fields = record.findall("field")
                model = record.get("model")
                if model == "ir.ui.view":
                    for arch in (f for f in fields if f.get("name") == "arch"):
                        for element in arch.iter():
                            if major >= 17 and ("attrs" in element.attrib or "states" in element.attrib):
                                report(relative, "xml.modifiers", "Odoo 17+ views use direct modifier expressions.")
                            if major >= 18 and (element.tag == "tree" or element.get("position") and (element.get("expr") or "").startswith("//tree")):
                                report(relative, "xml.list", "Odoo 18+ list view architecture uses list.")
                if major >= 18 and model == "ir.cron" and any(f.get("name") in {"numbercall", "doall"} for f in fields):
                    report(relative, "xml.cron", "Odoo 18+ ir.cron does not expose numbercall or doall.")
                if major >= 18 and model == "ir.actions.act_window":
                    if any(f.get("name") == "view_mode" and "tree" in (f.text or "").replace(" ", "").split(",") for f in fields):
                        report(relative, "xml.view_mode", "Odoo 18+ actions use list in view_mode.")
                if major == 20 and model in {"ir.model.access", "ir.rule"}:
                    report(relative, "xml.legacy_access", "Odoo 20 security uses ir.access with an operation and a domain.")
                if major < 20 and model == "ir.access":
                    report(relative, "xml.modern_access", "ir.access requires Odoo 20 in the supported series.")
                if major >= 19 and model == "res.groups" and any(f.get("name") == "category_id" for f in fields):
                    report(relative, "xml.group_category", "Odoo 19+ groups use privilege_id for categorization.")
        elif path.stem.split("-")[0] in {"ir.model.access", "ir.access"} and path in loaded:
            modern = path.name.startswith("ir.access")
            if modern != (major == 20):
                report(relative, "acl.series", "Odoo 20 loads ir.access.csv; earlier supported series load ir.model.access.csv.")
            model_key, group_key = ("model_id", "group_id/id") if modern else ("model_id:id", "group_id:id")
            try:
                rows = csv.DictReader(io.StringIO(source), strict=True)
                required = {model_key, group_key} | ({"operation"} if modern else set())
                if not required.issubset(rows.fieldnames or ()):
                    report(relative, "acl.header", "Verify the model, group and operation columns for the target series.", severity="warning")
                for row in rows:
                    value = row.get(model_key)
                    if value:
                        key = "model_" + value.replace(".", "_") if modern else value.removeprefix(root.name + ".")
                        acl_models.add(key)
                    if group_key in row and not row[group_key]:
                        report(relative, "acl.global", "Review the scope of access without a group.", rows.line_num, "warning")
            except csv.Error:
                report(relative, "csv.syntax", "Invalid ACL CSV.")

    for model in sorted(models - acl_models):
        report("__manifest__.py", "acl.review", f"Confirm intended access for {model}; no matching loaded ACL CSV entry detected.", severity="warning")

    pure_local_allowed = {}
    for model_name in local_defined_models:
        if model_name in local_model_delegates:
            continue
        parents = local_model_parents.get(model_name, set()) - {model_name}
        if all(p in _MIXIN_FIELDS for p in parents):
            allowed_names = set(_BASE_MODEL_FIELDS)
            for p in parents:
                allowed_names.update(_MIXIN_FIELDS[p])
            allowed_names.update(fname for (m, fname) in declared_fields if m == model_name)
            pure_local_allowed[model_name] = allowed_names

    # Compare menu references only to definitions in the same manifest sequence.
    local_ids = {n.get("id").removeprefix(root.name + ".") for path in loaded if path in xml_docs
                 for n in xml_docs[path].iter() if n.get("id")}
    seen = set()
    for path in loaded:
        if path not in xml_docs:
            continue
        for node in xml_docs[path].iter():
            if node.tag == "record" and node.get("model") == "ir.ui.view":
                owner = (node.findtext("field[@name='model']") or "").strip()
                has_inherit = node.find("field[@name='inherit_id']") is not None
                for arch in node.findall("field[@name='arch']"):
                    for rule, message in view_warnings(arch, owner, declared_fields, major, required_readonly):
                        report(path.relative_to(root), rule, message, severity="warning")
                    if owner in pure_local_allowed and not has_inherit:
                        allowed_names = pure_local_allowed[owner]
                        reported_unknown = set()
                        for fname in _top_level_view_fields(arch):
                            if fname not in allowed_names and fname not in reported_unknown:
                                reported_unknown.add(fname)
                                lineno = _find_xml_field_line(xml_sources.get(path, ""), fname)
                                report(
                                    path.relative_to(root),
                                    "xml.unknown_field",
                                    f"El campo '{fname}' no está declarado en el modelo local '{owner}'.",
                                    lineno,
                                    "error",
                                )
            if node.tag == "menuitem":
                for attr in ("parent", "action"):
                    ref = (node.get(attr) or "").removeprefix(root.name + ".")
                    if ref in local_ids and ref not in seen:
                        report(path.relative_to(root), "xml.menu_order",
                               f"Menu {attr} refers to a local ID defined later: {ref}")
            if node.get("id"):
                seen.add(node.get("id").removeprefix(root.name + "."))
    return {
        "series": f"{major}.0",
        "ok": not any(item["severity"] == "error" for item in findings),
        "files_checked": len(checked) + 1,
        "findings": findings,
        "runtime_validation": "not-run",
        "next": "Install/upgrade in the target Odoo and test workflows, permissions and inherited views.",
    }
