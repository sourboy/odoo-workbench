"""Local Odoo symbol graph. Edges point from consumers to their dependencies."""
import ast
from collections import Counter, defaultdict, deque
import json
import os
from pathlib import Path
import re
import asyncio
import tempfile

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

from .addon_walk import addon_sources
from .guidance import major_version

NAME = re.compile(r"[a-zA-Z_][\w.:-]{0,199}", re.ASCII)
TABLE = re.compile(r"\b(?:from|join|update|insert\s+into)\s+[\x22]?([a-z_]\w*)", re.I)


def _literal(expr):
    return expr.value if isinstance(expr, ast.Constant) and isinstance(expr.value, str) else ""


def _names(expr):
    return [_literal(v) for v in expr.elts] if isinstance(expr, (ast.Tuple, ast.List)) else [_literal(expr)]


def _python(text, module, link):
    tree = ast.parse(text)
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        attrs = {a.targets[0].id: a.value for a in node.body if isinstance(a, ast.Assign)
                 and len(a.targets) == 1 and isinstance(a.targets[0], ast.Name)}
        parents = [s for s in _names(attrs.get("_inherit")) if s]
        model = _literal(attrs.get("_name")) or (parents[0] if len(parents) == 1 else "")
        for parent in parents:
            link(module, "model:" + parent, "extends", node.lineno)
        if not model:
            continue
        owner = "model:" + model
        if "_name" in attrs:
            link(owner, module, "defined_by", node.lineno)
        for parent in parents:
            if parent != model:
                link(owner, "model:" + parent, "inherits", node.lineno)
        delegated = attrs.get("_inherits")
        if isinstance(delegated, ast.Dict):
            for parent in delegated.keys:
                link(owner, "model:" + _literal(parent), "delegates", delegated.lineno)
        for name, expr in attrs.items():
            if not isinstance(expr, ast.Call) or not isinstance(expr.func, ast.Attribute):
                continue
            if not isinstance(expr.func.value, ast.Name) or expr.func.value.id != "fields":
                continue
            field = f"field:{model}.{name}"
            link(field, owner, "field_of", expr.lineno)
            link(field, module, "defined_by", expr.lineno)
            kw = {arg.arg: _literal(arg.value) for arg in expr.keywords}
            if expr.func.attr in {"Many2one", "One2many", "Many2many"}:
                target = _literal(expr.args[0]) if expr.args else kw.get("comodel_name", "")
                if target:
                    link(field, "model:" + target, expr.func.attr, expr.lineno)
            if kw.get("compute"):
                link(field, f"method:{model}." + kw["compute"], "computed_by", expr.lineno)
        for fn in node.body:
            if not isinstance(fn, ast.FunctionDef):
                continue
            method = f"method:{model}.{fn.name}"
            link(method, owner, "method_of", fn.lineno)
            link(method, module, "defined_by", fn.lineno)
            for dec in fn.decorator_list:
                if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute) and dec.func.attr == "depends":
                    for arg in dec.args:
                        dep = _literal(arg).split(".")[0]
                        if dep:
                            link(method, f"field:{model}.{dep}", "depends", dec.lineno)
            for sub in ast.walk(fn):
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute):
                    obj = sub.func.value
                    if isinstance(obj, ast.Name) and obj.id == "self":
                        link(method, f"method:{model}.{sub.func.attr}", "calls", sub.lineno, True)
                    if sub.func.attr == "ref" and sub.args and _literal(sub.args[0]):
                        link(method, "xml:" + _literal(sub.args[0]), "ref", sub.lineno)
                if isinstance(sub, ast.Subscript) and _literal(sub.slice):
                    obj = sub.value
                    if (isinstance(obj, ast.Attribute) and obj.attr == "env") or (isinstance(obj, ast.Name) and obj.id == "env"):
                        link(method, "model:" + _literal(sub.slice), "env", sub.lineno)
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str) and re.search(
                        r"\b(select|update|insert|delete)\b", sub.value, re.I):
                    for table in TABLE.findall(sub.value):
                        link(method, "table:" + table, "sql", sub.lineno, True)


def _xml(text, name, module, link, templates, reports):
    def xmlid(value):
        return "xml:" + (value if "." in value else f"{name}.{value}")

    for record in ElementTree.fromstring(text).iter():
        tag = record.tag
        if tag not in {"record", "menuitem", "template", "report", "t"}:
            continue
        code = record.get("id") or record.get("t-name")
        if not code:
            continue
        source = xmlid(code)
        link(source, module, "defined_by", None)
        fields = {f.get("name"): (f.text or "").strip() for f in record.findall("field")}
        model = fields.get("model")
        if record.get("model") == "ir.actions.report" and model and fields.get("report_name"):
            reports[xmlid(fields["report_name"])].add(model)
        if record.get("model") == "ir.ui.view" and model:
            arch = record.find("field[@name='arch']")
            if arch is not None:
                # A nested list/form may already be on another comodel.
                stack = list(arch)
                while stack:
                    child = stack.pop()
                    if child.tag == "field" and child.get("name"):
                        link(source, f"field:{model}." + child.get("name"), "displays", None)
                    else:
                        stack.extend(child)
        if tag == "template":
            for loop in record.iter():
                alias = loop.get("t-as")
                if not alias or loop.get("t-foreach") != "docs":
                    continue
                for el in loop.iter():
                    obj, _, field = el.get("t-field", "").partition(".")
                    if obj == alias and field:
                        templates.append((source, field.split(".")[0]))
        for attr in ("action", "parent", "inherit_id", "t-inherit"):
            if record.get(attr):
                link(source, xmlid(record.get(attr)), attr, None)
        if tag == "report" and record.get("model"):
            link(source, "model:" + record.get("model"), "report", None)
        for element in record.iter():
            for attr in ("ref", "t-call"):
                if element.get(attr):
                    link(source, xmlid(element.get(attr)), attr, None)
            if element.tag != "field":
                continue
            key = element.get("name")
            value = (element.text or "").strip()
            if key in {"model", "res_model"} and value:
                link(source, "model:" + value, "uses_model", None)
            if key == "report_name" and value:
                link(source, xmlid(value), "renders", None)
            if key == "code" and record.get("model") in {"ir.cron", "ir.actions.server"}:
                for method in re.findall(r"\bmodel\.([a-zA-Z_]\w*)\(", value):
                    link(source, "callback:" + method, "invokes", None, True)


def build_graph(root, version, graphify=False):
    series = f"{major_version(version)}.0"
    nodes, links, seen = {}, [], set()
    reports, templates = defaultdict(set), []

    def link(src, dest, relation, line=None, inferred=False):
        if not all(NAME.fullmatch(s.partition(":")[2]) for s in (src, dest)):
            return
        location = f"L{line}" if line else None
        identity = (src, dest, relation, filename, line)
        if identity in seen:
            return
        if len(seen) >= 250000:
            raise ValueError("Grafo demasiado grande. Acota el árbol de addons.")
        seen.add(identity)
        for key in (src, dest):
            node = nodes.setdefault(key, {"id": key, "label": key.partition(":")[2],
                                          "kind": key.partition(":")[0], "file_type": "code"})
            if "source_file" not in node or (key == src and relation == "defined_by"):
                node.update(source_file=filename, source_location=location)
        links.append(dict(source=src, target=dest, relation=relation, source_file=filename,
                          source_location=location, confidence="INFERRED" if inferred else "EXTRACTED"))

    for addon, filename, text in addon_sources(root, series, {".py", ".xml", ".js", ".sql"}):
        name = addon["name"]
        module = "addon:" + name
        path = Path(filename)
        if path.name == "__manifest__.py":
            nodes[module] = dict(id=module, label=name, kind="addon", file_type="code",
                                 source_file=filename, source_location=None)
            for dep in addon["depends"]:
                link(module, "addon:" + dep, "depends_on")
        elif "tests" in path.parts:
            continue
        elif path.suffix == ".py":
            try:
                _python(text, module, link)
            except (SyntaxError, RecursionError) as exc:
                raise ValueError(f"Python no verificable en {filename}") from exc
        elif path.suffix == ".xml":
            try:
                _xml(text, name, module, link, templates, reports)
            except (ElementTree.ParseError, DefusedXmlException) as exc:
                raise ValueError(f"XML no verificable en {filename}") from exc
        elif path.suffix == ".sql":
            for table in TABLE.findall(text):
                link(module, "table:" + table, "sql", None, True)
        elif path.suffix == ".js":
            for dep in re.findall(r"""\bfrom\s+['"]@([a-zA-Z_]\w*)/""", text):
                link(module, "addon:" + dep, "imports", None, True)
            for template in re.findall(r"""\btemplate\s*=\s*['"]([\w.]+)['"]""", text):
                link(module, "xml:" + template, "owl", None, True)
    for template, field in templates:
        filename = nodes[template]["source_file"]
        for model in sorted(reports[template]):
            link(template, f"field:{model}.{field}", "report_field", None, True)
    for key in sorted(list(nodes)):
        filename = nodes[key]["source_file"]
        if key.startswith("model:"):
            table = "table:" + nodes[key]["label"].replace(".", "_")
            if table in nodes:
                link(table, key, "default_table", None, True)
        if key.startswith("method:"):
            cb = "callback:" + key.rsplit(".", 1)[-1]
            if cb in nodes:
                link(cb, key, "possible_callback", None, True)
    graph = {"directed": True, "multigraph": True, "graph": {"series": series, "engine": "odoo-dev"},
             "nodes": list(nodes.values()), "links": links}
    if graphify:
        membership = _communities(nodes, links)
        for n in graph["nodes"]:
            n["community"] = membership[n["id"]]
        graph["graph"].update(engine="graphify", communities=len(set(membership.values())))
    return graph


def _communities(nodes, links):
    # Only the CLI can opt into this provider. Give it opaque identifiers,
    # no project directory, labels, source paths, prompts or inherited secrets.
    python = Path.home() / ".local/share/odoo-dev/graphify" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        raise ValueError("Falta el entorno opcional de Graphify. Consulta docs/p0-ingenieria.md.")
    ids = {key: f"n{i}" for i, key in enumerate(nodes)}
    payload = {"nodes": [dict(id=k, label=k, source_file="graph", file_type="code")
                         for k in ids.values()],
               "edges": [dict(source=ids[e["source"]], target=ids[e["target"]],
                              source_file="graph", relation="uses", confidence=e["confidence"]) for e in links]}
    worker = Path(__file__).with_name("graphify_worker.py").resolve()
    async def run_worker(tmp):
        proc = await asyncio.create_subprocess_exec(
            str(python), "-I", "-B", str(worker), cwd=tmp,
            env={"HOME": tmp, "TMPDIR": tmp, "PATH": os.defpath},
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        try:
            stdout, _ = await asyncio.wait_for(proc.communicate(json.dumps(payload).encode()), 90)
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
        if proc.returncode:
            raise ValueError
        return json.loads(stdout)

    try:
        with tempfile.TemporaryDirectory() as tmp:
            membership = asyncio.run(run_worker(tmp))
        if (not isinstance(membership, dict) or set(membership) != set(ids.values())
                or any(type(v) is not int for v in membership.values())):
            raise ValueError
        return {key: membership[alias] for key, alias in ids.items()}
    except (OSError, asyncio.TimeoutError, ValueError) as exc:
        raise ValueError("Graphify no produjo un mapa completo. Revisa el entorno aislado.") from exc


def summarize(graph, symbol="", depth=2):
    if not 1 <= depth <= 6:
        raise ValueError("Usa una profundidad de 1 a 6.")
    links = graph["links"]
    result = {**graph["graph"], "nodes": len(graph["nodes"]), "edges": len(links),
              "confidence": dict(Counter(e["confidence"] for e in links)),
              "scope": "Estático. Confirmar enlaces inferidos, registro y permisos en Odoo."}
    if not symbol:
        return result
    choices = [n["id"] for n in graph["nodes"] if n["id"] == symbol or n["label"] == symbol]
    if len(choices) != 1:
        raise ValueError("Símbolo ausente o ambiguo. Especifica su clase, por ejemplo model:ir.attachment.")
    inverse = defaultdict(list)
    for e in links:
        inverse[e["target"]].append(e)
    seen = {choices[0]}
    queue = deque([(choices[0], 0)])
    rows = []
    relations = 0
    while queue:
        key, distance = queue.popleft()
        if distance == depth:
            continue
        for edge in inverse[key]:
            # A module using a model does not make every symbol in that module a consumer.
            if distance and key.startswith("addon:") and edge["relation"] == "defined_by":
                continue
            source = edge["source"]
            if source not in seen:
                seen.add(source)
                queue.append((source, distance+1))
            relations += 1
            if len(rows) < 120:
                rows.append(dict(edge, depth=distance+1))
    result.update(symbol=choices[0], affected=len(seen)-1, relations=rows,
                  total_relations=relations, truncated=relations > len(rows))
    return result


def private_output(output, root, suffix):
    path = Path(output).expanduser()
    folder = path.parent.resolve(strict=True)
    if (folder.is_relative_to(Path(root).resolve()) or any((d / ".git").exists() for d in (folder, *folder.parents))
            or path.suffix != suffix):
        raise ValueError(f"Elige un archivo {suffix} fuera de Git y del proyecto inspeccionado.")
    fd = os.open(folder / path.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    return os.fdopen(fd, "w", encoding="utf-8")


def export_private(graph, output, root):
    with private_output(output, root, ".json") as f:
        json.dump({"privacy": "odoo-dev-private-graph", **graph}, f, ensure_ascii=False, indent=2)
