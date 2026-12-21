"""Read-only operational risk triage. Volumes are supplied by the operator, never inferred."""
import ast
from pathlib import Path
import re

from .impact import _snapshot, analyze_changes
from .native import field_type, literal, model_info
from .inventory import read_source
from .sources import series

LEVELS = ("low", "medium", "high", "critical")
PLANS = {
    "recompute": [
        "Identificar modelo, disparadores @api.depends, relaciones y filas que se invalidan por cada escritura.",
        "Medir en una copia representativa el volumen afectado, consultas, p95, memoria máxima, WAL y bloqueos.",
        "Si solo sirve para reportar, comparar agregación acotada, resumen incremental y réplica analítica con permisos.",
        "Si debe almacenarse, separar el cambio de esquema del relleno histórico y ensayar la actualización en una copia.",
        "Procesar lotes con clave estable, límite medido y punto de reanudación idempotente bajo control de la migración.",
        "Simular interrupciones, conciliar totales por compañía y moneda y detenerse si se supera el presupuesto aprobado.",
    ],
    "filestore": [
        "Identificar compañía, adjuntos afectados y referencias compartidas. Detener cualquier borrado masivo.",
        "Crear un respaldo consistente de base y filestore o almacenamiento externo en el mismo punto de recuperación.",
        "Restaurar ambos en aislamiento y comprobar lectura, permisos, tamaño y contenido de adjuntos de muestra.",
        "Usar la API de adjuntos del proyecto y ensayar reversión. No borrar rutas de datos directamente.",
    ],
    "database": [
        "Delimitar tablas, filas, permisos y transacciones. Confirmar el plan y los bloqueos sobre una copia.",
        "Preparar y restaurar un respaldo coherente con los archivos. Validar tiempos de recuperación.",
        "Priorizar operaciones ORM. Si hay migración, ensayar lotes reanudables y comprobar integridad y conciliación.",
    ],
    "volume": [
        "Medir selectividad y cardinalidad con datos de prueba representativos y límites de tiempo y memoria.",
        "Acotar dominio y columnas, usar agregación o lotes por clave estable y verificar consultas y memoria por lote.",
        "Para ClickHouse validar rezago, permisos, duplicados y conciliación contra el mismo corte de PostgreSQL.",
    ],
    "security": [
        "Revisar la elevación de privilegios y las reglas de acceso por usuario, compañía y operación.",
        "Probar casos permitidos y denegados, incluidos reportes, exportaciones y adjuntos.",
    ],
}
EVIDENCE = {"recompute": ["load", "reconciliation", "restore", "backfill"],
            "volume": ["load", "reconciliation"], "database": ["restore", "integrity"],
            "filestore": ["restore", "attachments"], "security": ["permissions"]}
SQL_WRITE = re.compile(r"\b(?:DELETE\s+FROM|UPDATE\s+[\w.\"]+\s+SET|INSERT\s+INTO|ALTER\s+TABLE|CREATE\s+INDEX)\b", re.I)
SQL_DESTROY = re.compile(r"\b(?:DROP\s+(?:TABLE|COLUMN|SCHEMA|DATABASE)|TRUNCATE)\b", re.I)


def _sql(text, line, add):
    if SQL_DESTROY.search(text):
        add("database", "critical", "sql.destructive", line, "Posible pérdida de datos por DDL destructivo.")
    elif SQL_WRITE.search(text):
        add("database", "high", "sql.write", line, "SQL de escritura o cambio de esquema. Revisar bloqueos y caché ORM.")
    if re.search(r"\bir_attachment\b", text, re.I) and (SQL_WRITE.search(text) or SQL_DESTROY.search(text)):
        add("filestore", "critical", "attachment.sql", line, "Modificación directa de metadatos de adjuntos.")


def _sparse_range(domain):
    """Match literal domains spanning min(batch)..max(batch) on the same column."""
    if not isinstance(domain, (ast.List, ast.Tuple)):
        return False
    lower, upper = set(), set()
    for term in domain.elts:
        if not isinstance(term, (ast.List, ast.Tuple)) or len(term.elts) != 3:
            continue
        column, op, expr = term.elts
        if not isinstance(column, ast.Constant) or not isinstance(column.value, str) or not isinstance(op, ast.Constant):
            continue
        if isinstance(expr, ast.BinOp) and isinstance(expr.op, (ast.Add, ast.Sub)) and isinstance(expr.right, ast.Constant):
            expr = expr.left
        if not isinstance(expr, ast.Call) or not isinstance(expr.func, ast.Name) or len(expr.args) != 1:
            continue
        key = (column.value, ast.dump(expr.args[0]))
        if op.value in ('>=', '>') and expr.func.id == 'min':
            lower.add(key)
        if op.value in ('<=', '<') and expr.func.id == 'max':
            upper.add(key)
    return bool(lower & upper)


def _python(text, add):
    tree = ast.parse(text)
    attachments = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            model, parents, _ = model_info(node)
            if "ir.attachment" in [model, *parents]:
                attachments.update(ast.walk(node))
            for item in node.body:
                if not isinstance(item, ast.Assign) or not field_type(item.value):
                    continue
                options = {k.arg: k.value for k in item.value.keywords}
                store = options.get("store")
                stored = store is not None and not (isinstance(store, ast.Constant) and store.value is False)
                if stored and ("compute" in options or "related" in options):
                    name = getattr(item.targets[0], "id", "?")
                    add("recompute", "high", "field.stored_compute", item.lineno,
                        f"{model}.{name} puede invalidar y recalcular filas históricas. Verificar el alcance.")
                if any(isinstance(options.get(k), ast.Constant) and options[k].value is True for k in ("required", "index")):
                    add("database", "medium", "field.schema", item.lineno,
                        "Campo obligatorio o indexado. Comprobar datos previos y coste de actualización.")
        if isinstance(node, ast.FunctionDef) and (node.name.startswith("_compute_") or any(
                isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "depends" for d in node.decorator_list)):
            add("recompute", "high", "compute.dependency", node.lineno,
                "Verificar si el cálculo invalida campos almacenados, incluso en otros módulos.")
        if not isinstance(node, ast.Call):
            continue
        fn = getattr(node.func, "attr", "") or getattr(node.func, "id", "")
        if fn in {"execute", "executemany"} and node.args:
            sql = literal(node.args[0])
            if sql:
                _sql(sql, node.lineno, add)
            else:
                add("database", "high", "sql.unresolved", node.lineno, "Revisar SQL construido indirectamente.")
        if fn in {"_file_delete", "_file_write", "_gc_file_store", "rmtree", "remove", "unlink", "rmdir", "replace"}:
            receiver = ast.unparse(node.func)
            if fn in {"_file_delete", "_file_write", "_gc_file_store", "rmtree", "rmdir"} or (
                    fn in {"unlink", "remove", "replace"} and (
                    node in attachments or "ir.attachment" in receiver or receiver.startswith(("os.", "shutil.", "Path("))
                    or "filestore" in receiver.lower())):
                add("filestore", "critical", "files.mutation", node.lineno, "Operación con riesgo de sobrescritura o borrado de archivos.")
            elif fn == "unlink":
                add("database", "high", "orm.unlink", node.lineno, "Borrado de registros. Comprobar cascadas y adjuntos.")
                add("filestore", "high", "files.unlink", node.lineno, "Confirmar si el receptor elimina adjuntos o rutas físicas.")
        if fn in {"search", "search_read", "search_fetch"}:
            kwargs = {kw.arg: kw.value for kw in node.keywords}
            domain = node.args[0] if node.args else kwargs.get("domain")
            limit_pos = 2 if fn == "search" else 3
            limit = kwargs.get("limit", node.args[limit_pos] if len(node.args) > limit_pos else None)
            bounded = isinstance(limit, ast.Constant) and type(limit.value) is int and limit.value > 0
            if not bounded and (domain is None or (isinstance(domain, (ast.List, ast.Tuple)) and not domain.elts)):
                add("volume", "high", "orm.unbounded", node.lineno, "Búsqueda sin dominio selectivo ni límite positivo verificable.")
            elif not bounded and _sparse_range(domain):
                add("volume", "high", "orm.sparse_range", node.lineno,
                    "El intervalo mínimo–máximo puede leer el histórico entre claves dispersas. "
                    "Comparar filas devueltas con las necesarias y probar huecos reales antes de acotar.")
        if fn == "sudo":
            add("security", "medium", "orm.sudo", node.lineno, "Confirmar alcance de permisos y compañías.")


def assess_risk(project, version, *, count=0, before="", previous_version="", strict=False):
    if type(count) is not int or count < 0:
        raise ValueError("El volumen debe ser un entero no negativo. Cero indica desconocido.")
    if previous_version and not before:
        raise ValueError("Indica la carpeta anterior para comparar las series.")
    root = Path(project).expanduser().resolve()
    target = series(version)
    after = _snapshot(root, target)
    if not after:
        raise ValueError("No se encontraron módulos en la carpeta seleccionada.")
    impact = analyze_changes(root, Path(before), version, previous_version=previous_version) if before else None
    findings = []
    ui_changes = set()
    if impact:
        for changed in impact["changes"].values():
            for filename in changed["files"]:
                if "/views/" in "/" + filename or "/static/src/" in "/" + filename:
                    ui_changes.add(filename)
    def add(area, severity, rule, line, message):
        findings.append({"addon": name, "file": filename, "line": line, "area": area, "severity": severity,
                         "rule": rule, "message": message})
    for name, addon in after.items():
        for filename in addon.files:
            if impact and filename not in impact["changes"].get(name, {}).get("files", ()):
                continue
            if "tests" in Path(filename).relative_to(addon.path).parts:
                continue
            if "/static/src/" in "/" + filename and filename.endswith((".js", ".xml", ".scss", ".css", ".ts")):
                ui_changes.add(filename)
            if filename.endswith(".py"):
                _python(read_source(root / filename), add)
            elif filename.endswith(".sql"):
                _sql(read_source(root / filename), 1, add)
            elif filename.endswith(".xml"):
                text = read_source(root / filename)
                if re.search(r"""<menuitem\b|model\s*=\s*['"]ir\.(?:ui\.view|actions\.act_window)['"]""", text):
                    ui_changes.add(filename)
                if re.search(r"<delete\b", text):
                    add("database", "high", "xml.delete", 1, "Borrado declarativo de datos al cargar el módulo.")
                    if "ir.attachment" in text:
                        add("filestore", "critical", "attachment.delete", 1, "Revisar eliminación de adjuntos.")
            if "/security/" in "/" + filename:
                add("security", "medium", "rules.access", 1, "Se incluyen permisos o reglas de registro.")
    if impact:
        for contract in impact["contracts"]:
            if contract["kind"] in {"model", "field"} and contract["change"] != "definition":
                name, filename = contract["addon"], contract["before_file"]
                add("database", "high", "schema.contract", None,
                    f"Verificar conservación de datos al retirar o cambiar {contract['name']}.")
        for name, change in impact["changes"].items():
            if change["status"] == "removed":
                filename = change["files"][0]
                add("database", "high", "addon.removed", None, "Comprobar desinstalación, tablas y datos históricos.")
    areas = sorted({f["area"] for f in findings})
    level = max((f["severity"] for f in findings), default="low", key=LEVELS.index)
    errors = impact["errors"] if impact else []
    steps = {key: list(PLANS[key]) for key in areas}
    for key in ("recompute", "volume"):
        if key in steps and count:
            steps[key].insert(0, f"Evaluar el peor caso sobre {count:,} registros declarados y medir cuántos se tocan.")
    return {"series": target, "level": level, "scope": "changed files" if before else "all addon sources",
            "declared_records": count or None, "affected_rows": None, "runtime_validation": "not-run",
            "changes": impact["changes"] if impact else {},
            "references": impact["references"] if impact else [],
            "impact_chains": impact["impact_chains"] if impact else {}, "errors": errors,
            "test_addons": impact["test_addons"] if impact else sorted(after),
            "report_candidates": impact["report_candidates"] if impact else {
                n: sorted(a.reports) for n, a in after.items() if a.reports},
            "warnings": impact["warnings"] if impact else [],
            "findings": findings, "steps": steps,
            "ui_files": sorted(ui_changes),
            "required_evidence": sorted({e for key in areas for e in EVIDENCE[key]} | ({"ux"} if ui_changes else set())),
            "ok": not errors and not (strict and level in {"high", "critical"})}


def risk_summary(report):
    labels = {"low": "bajo", "medium": "medio", "high": "alto", "critical": "crítico"}
    rows = [f"Riesgo {labels[report['level']]} · Odoo {report['series']}",
            f"Registros declarados · {report['declared_records'] or 'sin medir'} · Filas afectadas por confirmar",
            "Probar " + (", ".join(report["test_addons"]) or "alcance pendiente")]
    for f in report["findings"]:
        rows.append(f"  {f['file']}:{f['line'] or '?'} · {labels[f['severity']]} · {f['message']}")
    for area, steps in report["steps"].items():
        rows.append(f"Pasos recomendados · {area}")
        rows.extend(f"  {i}. {step}" for i, step in enumerate(steps, 1))
    rows.extend(report["warnings"] + report["errors"])
    return "\n".join(rows)
