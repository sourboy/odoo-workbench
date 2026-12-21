"""Static, dependency-scoped evidence for Odoo models. Never import the inspected code."""
import ast
from collections import defaultdict
import difflib
import hashlib
from pathlib import Path
import re

from defusedxml import ElementTree

from .inventory import MODULE, inspect_project, manifest, read_source
from .sources import resolve_source, series


def literal(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else ""


def attributes(cls):
    return {s.targets[0].id: s.value for s in cls.body
            if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name)}


def model_info(cls):
    attrs = attributes(cls)
    inherit = attrs.get("_inherit")
    parents = ([literal(v) for v in inherit.elts] if isinstance(inherit, (ast.List, ast.Tuple))
               else [literal(inherit)])
    parents = [p for p in parents if p]
    name = literal(attrs.get("_name")) or (parents[0] if len(parents) == 1 else "")
    delegates = attrs.get("_inherits")
    return name, parents, [literal(k) for k in delegates.keys] if isinstance(delegates, ast.Dict) else []


def field_type(value):
    if isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute):
        obj = value.func.value
        if isinstance(obj, ast.Name) and obj.id == "fields":
            return value.func.attr
    return ""


def signature(fn):
    args = fn.args
    pos = [*args.posonlyargs, *args.args]
    items = []
    for i, arg in enumerate(pos):
        items.append(arg.arg + ("=…" if i >= len(pos) - len(args.defaults) else ""))
        if i + 1 == len(args.posonlyargs):
            items.append("/")
    if args.vararg or args.kwonlyargs:
        items.append("*" + (args.vararg.arg if args.vararg else ""))
    for arg, default in zip(args.kwonlyargs, args.kw_defaults):
        items.append(arg.arg + ("=…" if default else ""))
    if args.kwarg:
        items.append("**" + args.kwarg.arg)
    return "(" + ", ".join(items) + ")"


def imported_files(folder):
    """Follow literal relative imports from __init__.py. Ignore unimported example/test files."""
    todo, visited = [folder / "__init__.py"], set()
    while todo:
        path = todo.pop()
        if path in visited:
            continue
        visited.add(path)
        if len(visited) > 5000 or not path.resolve().is_relative_to(folder):
            raise ValueError(f"Incomplete or external import tree in {folder.name}.")
        text = read_source(path)
        tree = ast.parse(text)
        yield path, text, tree
        for node in tree.body:
            if not isinstance(node, ast.ImportFrom) or not node.level:
                continue
            parent = path.parents[node.level - 1] if node.level <= len(path.parents) else None
            if not parent or not parent.is_relative_to(folder):
                continue
            parent = parent.joinpath(*(node.module or "").split("."))
            for child in [parent, *(parent / a.name for a in node.names if a.name != "*")]:
                if not child.is_relative_to(folder):
                    continue
                entry = child / "__init__.py" if child.is_dir() else child.with_suffix(".py")
                if entry.is_file():
                    todo.append(entry)


class Index:
    def __init__(self, version, location, local, extra_paths=()):
        self.extra_paths = extra_paths
        self.version, self.root, core = resolve_source(version, location)
        self.local = local
        self.models = defaultdict(list)
        self.parents = defaultdict(set)
        self.members = defaultdict(list)
        self.access_columns = {}
        self.loaded = {}
        self.problems = []
        self.digests = {}
        self._record("odoo/release.py", read_source(self.root / "odoo/release.py"))
        text = read_source(core)
        file = core.relative_to(self.root).as_posix()
        self._record(file, text)
        self._index(ast.parse(text), "@orm", file, core=True)
        if not self.models.get("*"):
            raise ValueError("Falta la clase BaseModel en la fuente ORM. Verifica la serie y la ruta.")

    def _record(self, file, text):
        self.digests[file] = hashlib.sha256(text.encode()).hexdigest()

    def _index(self, tree, addon, file, core=False):
        def location(node):
            return {"provider": addon, "file": file, "line": node.lineno,
                    "origin": "project" if addon in self.local else "external" if file.startswith("external/") else "odoo"}
        for cls in tree.body:
            if not isinstance(cls, ast.ClassDef):
                continue
            if core and cls.name == "MetaModel":
                for call in ast.walk(cls):
                    if (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                            and call.func.id == "add_default" and len(call.args) == 2
                            and isinstance(call.args[1], ast.Call)):
                        key, constructor = literal(call.args[0]), call.args[1].func
                        if key in {"create_uid", "create_date", "write_uid", "write_date"}:
                            self.access_columns[key] = {**location(call), "contract": ast.unparse(constructor).split(".")[-1]}
            model, parents, delegates = model_info(cls)
            if core and cls.name == "BaseModel":
                model = "*"
            if not model:
                continue
            if model == "*" or literal(attributes(cls).get("_name")):
                self.models[model].append(location(cls))
            attrs = attributes(cls)
            # Only model definitions with literal ORM defaults are safe to attribute here.
            logging = attrs.get("_log_access", attrs.get("_auto", ast.Constant(True)))
            if (literal(attrs.get("_name")) and model not in parents and "_abstract" not in attrs
                    and "_register" not in attrs and isinstance(logging, ast.Constant) and logging.value is True
                    and any(ast.unparse(b) in ("models.Model", "models.TransientModel") for b in cls.bases)):
                for name, origin in self.access_columns.items():
                    if name not in attrs:
                        self.members[model, "field", name].append(origin)
            for parent in set(parents + delegates) - {"", model}:
                self.parents[model].add((parent, addon, parent in delegates))
            for stmt in cls.body:
                if isinstance(stmt, ast.FunctionDef):
                    self.members[model, "method", stmt.name].append({**location(stmt), "contract": signature(stmt)})
                elif isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name):
                    kind = field_type(stmt.value)
                    if kind:
                        self.members[model, "field", stmt.targets[0].id].append({**location(stmt), "contract": kind})

    def load(self, requested):
        todo, scope = ["base", *requested], {"@orm"}
        while todo:
            name = todo.pop()
            if not MODULE.fullmatch(name):
                raise ValueError("Invalid technical addon name.")
            if name in scope:
                continue
            scope.add(name)
            if name not in self.loaded:
                self.loaded[name] = []
                native = [self.root / p / name for p in ("odoo/addons", "addons")
                          if (self.root / p / name / "__manifest__.py").is_file()]
                external = [p / name for p in self.extra_paths if (p / name / "__manifest__.py").is_file()]
                native.extend(external)
                if name in self.local:
                    native.append(self.local[name])
                if len(native) != 1:
                    self.problems.append(f"{name}: {'duplicate provider' if native else 'dependency not found'}")
                    continue
                folder = native[0]
                if folder.is_symlink() or (name not in self.local and folder not in external
                                           and not folder.resolve().is_relative_to(self.root)):
                    raise ValueError(f"Invalid addon root for {name}.")
                prefix = ("project/" + name if name in self.local else
                          "external/" + name if folder in external else folder.relative_to(self.root).as_posix())
                meta = manifest(folder / "__manifest__.py")
                if not meta["installable"] or meta["series_hint"] not in {None, self.version}:
                    self.problems.append(f"{name}: check installable flag and version")
                self.loaded[name] = meta["depends"]
                self._record(prefix + "/__manifest__.py", read_source(folder / "__manifest__.py"))
                for path, text, tree in imported_files(folder):
                    file = prefix + "/" + path.relative_to(folder).as_posix()
                    self._record(file, text)
                    self._index(tree, name, file)
            todo.extend(self.loaded[name])
        return scope

    def lookup(self, scope, model, kind, name, skip=""):
        def allowed(entries):
            return [e for e in entries if e["provider"] in scope and e["provider"] != skip]
        # super() excludes the overriding member, not the model introduced by this addon.
        models = [e for e in self.models.get(model, []) if e["provider"] in scope]
        records = models if kind == "model" else []
        possible = set()
        todo, seen = [model], set()
        if models:
            todo.extend(["*", "base"])
        while models and todo and kind != "model":
            key = todo.pop()
            if key in seen:
                continue
            seen.add(key)
            records.extend(allowed(self.members.get((key, kind, name), [])))
            todo.extend(parent for parent, module, delegated in sorted(self.parents.get(key, ()))
                        if module in scope and (not delegated or kind == "field"))
        if not records and models:
            possible = {token for (m, k, token), values in self.members.items()
                        if m in seen and k == kind and allowed(values)}
        known = {"name_get": "_compute_display_name", "check_access_rights": "check_access"}
        related = known.get(name)
        return {"model": model, "kind": kind, "name": name,
                "status": "found" if records else "not_found_in_scope" if models else "model_not_found_in_scope",
                "review_alternative": related if related in possible else None,
                "definitions": records, "similar_names": difflib.get_close_matches(name, sorted(possible), n=3)}


def _receiver(node, owner, aliases):
    if isinstance(node, ast.Name):
        return owner if node.id == "self" else aliases.get(node.id, "")
    if isinstance(node, ast.Subscript) and ((isinstance(node.value, ast.Attribute) and node.value.attr == "env")
                                            or isinstance(node.value, ast.Name) and node.value.id == "env"):
        return literal(node.slice)
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name) and node.func.id == "super":
            return owner
        if isinstance(node.func, ast.Attribute) and node.func.attr in {
                "sudo", "with_company", "with_context", "with_user", "browse", "search", "filtered", "exists"}:
            return _receiver(node.func.value, owner, aliases)
    return ""


def _function_usages(fn, owner, file):
    aliases = {}
    nodes = sorted(ast.walk(fn), key=lambda node: getattr(node, "lineno", 0))
    calls = {n.func for n in nodes if isinstance(n, ast.Call)}
    for node in nodes:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            aliases[node.targets[0].id] = _receiver(node.value, owner, aliases)
        if isinstance(node, ast.For) and isinstance(node.target, ast.Name):
            aliases[node.target.id] = _receiver(node.iter, owner, aliases)
        if isinstance(node, ast.Subscript):
            model = _receiver(node, owner, aliases)
            if model:
                yield model, "model", model, file, node.lineno, False
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.args:
            model = _receiver(node.func.value, owner, aliases)
            if model and node.func.attr in {"create", "write", "read", "mapped"}:
                value = node.args[0]
                items = value.elts if isinstance(value, (ast.List, ast.Tuple)) else [value]
                for entry in items:
                    keys = entry.keys if isinstance(entry, ast.Dict) else [entry]
                    for key in keys:
                        if literal(key):
                            yield model, "field", literal(key).split(".")[0], file, key.lineno, False
        if not isinstance(node, ast.Attribute):
            continue
        model = _receiver(node.value, owner, aliases)
        if not model:
            continue
        method = node in calls
        if not method and (node.attr.startswith("_") or node.attr in {
                "env", "id", "ids", "display_name", "create_uid", "create_date", "write_date", "write_uid"}):
            continue
        parent_call = (isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name)
                       and node.value.func.id == "super")
        yield model, "method" if method else "field", node.attr, file, node.lineno, parent_call


def usages(folder):
    """Inspect simple recordset receivers, declarative hooks and model-bound XML."""
    for path, _, tree in imported_files(folder):
        file = path.relative_to(folder).as_posix()
        for cls in tree.body:
            if isinstance(cls, ast.FunctionDef):
                yield from _function_usages(cls, "", file)
            if not isinstance(cls, ast.ClassDef):
                continue
            owner, parents, delegates = model_info(cls)
            for parent in parents + delegates:
                yield parent, "model", parent, file, cls.lineno, False
            for item in cls.body:
                if isinstance(item, ast.FunctionDef):
                    yield from _function_usages(item, owner, file)
                    for dec in item.decorator_list:
                        if owner and isinstance(dec, ast.Call) and getattr(dec.func, "attr", "") in {
                                "depends", "constrains", "onchange"}:
                            for arg in dec.args:
                                if literal(arg):
                                    yield owner, "field", literal(arg).split(".")[0], file, arg.lineno, False
                if owner and isinstance(item, ast.Assign) and field_type(item.value):
                    for kw in item.value.keywords:
                        if kw.arg in {"compute", "inverse", "search"} and literal(kw.value):
                            yield owner, "method", literal(kw.value), file, kw.value.lineno, False
    raw = ast.literal_eval(read_source(folder / "__manifest__.py"))
    for rel in raw.get("data", []):
        if not isinstance(rel, str) or not rel.endswith(".xml"):
            continue
        path = folder / rel
        if not path.resolve().is_relative_to(folder):
            raise ValueError("XML file outside addon.")
        doc = ElementTree.fromstring(read_source(path), forbid_dtd=True)
        for record in doc.iter("record"):
            if record.get("model") != "ir.ui.view":
                continue
            values = {f.get("name"): f for f in record.findall("field")}
            if "model" not in values or "arch" not in values:
                continue
            model = (values["model"].text or "").strip()
            stack = list(values["arch"])
            while stack:
                elem = stack.pop()
                if elem.tag == "field" and elem.get("name"):
                    yield model, "field", elem.get("name"), rel, None, False
                elif elem.tag == "button" and elem.get("type") == "object" and elem.get("name"):
                    yield model, "method", elem.get("name"), rel, None, False
                else:
                    stack.extend(elem)


def _verify(version, source, project, model, methods, fields, addons, extra_paths=()):
    local = {}
    if project:
        root = Path(project).expanduser().resolve()
        scan = inspect_project(root, _review=True)
        if scan["problems"] or scan["duplicate_names"] or not scan["addons"]:
            raise ValueError("Select a readable tree with unique addon names and no cycles.")
        local = {a["name"]: root / a["path"] for a in scan["addons"]}
    index = Index(version, source, local, extra_paths)
    checks = []
    if model:
        if not re.fullmatch(r"[a-zA-Z_]\w*(?:\.\w+)*", model):
            raise ValueError("Invalid model name.")
        scope = index.load(addons)
        checks.append(index.lookup(scope, model, "model", model))
        for kind, names in (("method", methods), ("field", fields)):
            for name in names:
                if not MODULE.fullmatch(name):
                    raise ValueError("Invalid technical identifier.")
                checks.append(index.lookup(scope, model, kind, name))
    elif local:
        for addon, folder in local.items():
            scope = index.load([addon])
            for receiver, kind, name, file, line, parent_call in usages(folder):
                item = index.lookup(scope, receiver, kind, name, addon if parent_call else "")
                checks.append({**item, "addon": addon, "use_file": file, "use_line": line})
    else:
        raise ValueError("Indica una carpeta de addons o --model y --addon.")
    digest = hashlib.sha256()
    for file, value in sorted(index.digests.items()):
        digest.update(f"{file}\0{value}\n".encode())
    problems = sorted(set(index.problems))
    missing = [c for c in checks if c["status"] != "found"]
    return {"series": index.version, "files_sha256": digest.hexdigest(), "modules": sorted(index.loaded),
            "scope": "static literal references, declared dependencies, no runtime registry",
            "problems": problems, "checked": len(checks), "unresolved": len(missing), "checks": checks,
            "ok": not (missing or problems), "runtime_validation": "not-run"}


def verify(version, *, source="", project="", model="", methods=(), fields=(), addons=(),
           previous_version="", previous_source="", before="", extra_paths=(), previous_paths=()):
    from .workspace import review_scope
    if (previous_source or before) and not previous_version:
        raise ValueError("Indica --from-version para la migración.")
    if project and not extra_paths:
        project, _, source, extra_paths = review_scope(project, version, source)
    if before and not previous_paths:
        before, _, previous_source, previous_paths = review_scope(before, previous_version, previous_source)
    if not model and (methods or fields or addons):
        raise ValueError("Indica --model para una consulta directa.")
    if previous_version and series(previous_version) == series(version):
        raise ValueError("Para una migración selecciona dos series distintas.")
    if previous_version:
        resolve_source(previous_version, previous_source)
    try:
        result = _verify(version, source, project, model, methods, fields, addons, extra_paths)
        if previous_version:
            old = _verify(previous_version, previous_source, before or project, model, methods, fields, addons, previous_paths)
            def contracts(report):
                return {(c["model"], c["kind"], c["name"]): {d.get("contract", "") for d in c["definitions"]}
                        for c in report["checks"]}
            a, b = contracts(old), contracts(result)
            result["migration"] = {"from": old["series"], "source_sha256": old["files_sha256"],
                                   "previous_issues": old["problems"], "previous_checks": old["checks"],
                                   "differences": [{"model": k[0], "kind": k[1], "name": k[2],
                                                    "before": sorted(a.get(k, ())), "after": sorted(b.get(k, ()))}
                                                   for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)]}
            result["ok"] = result["ok"] and old["ok"]
        return result
    except (SyntaxError, RecursionError, ElementTree.ParseError) as exc:
        raise ValueError(f"No se pudo interpretar la fuente con este Python ({type(exc).__name__}).") from exc


def verification_summary(report):
    rows = []
    def describe(version, checks, problems):
        missing = [item for item in checks if not item["definitions"]]
        rows.append(f"Odoo {version} · {len(checks)} referencias · {len(missing)} sin comprobar")
        rows.extend(problems)
        for c in (checks if len(checks) <= 12 else missing)[:25]:
            token = c["model"] if c["kind"] == "model" else f"{c['model']}.{c['name']}"
            if c.get("use_file"):
                token += f" en {c['addon']}/{c['use_file']}:{c['use_line'] or '?'}"
            if not c["definitions"]:
                suggestions = ", ".join(c["similar_names"])
                rows.append(f"  Sin confirmar · {token}" + (f" · nombres parecidos: {suggestions}" if suggestions else ""))
                if c.get("review_alternative"):
                    rows.append(f"  Revisar {c['review_alternative']} y su contrato antes de adaptar el código.")
            for d in c["definitions"][:3]:
                rows.append(f"  {token} · {d.get('contract', 'modelo')} · {d['file']}:{d['line']}")
    if "migration" in report:
        old = report["migration"]
        describe(old["from"], old["previous_checks"], old["previous_issues"])
        rows.append(f"Diferencias entre referencias y contratos · {len(old['differences'])}")
    describe(report["series"], report["checks"], report["problems"])
    rows.append("Análisis estático. Usa --json para el detalle. Confirmar el registro de Odoo y ejecutar pruebas.")
    return "\n".join(rows)
