"""Defensive static checks. Never log values, run project code or contact a service."""
import ast
import csv
import io
import re

from pathlib import Path

from .addon_walk import addon_sources
from .guidance import major_version

SENSITIVE = re.compile(r"password|secret|api_?key|token|presigned|signature|authorization|access_key", re.I)
WRITE = ("perm_write", "perm_create", "perm_unlink")


def _acl(text, add):
    rows = csv.DictReader(io.StringIO(text), strict=True)
    header = rows.fieldnames or []
    group = next((k for k in ("group_id:id", "group_id/id", "group_id") if k in header), None)
    if len(header) != len(set(header)) or not set(WRITE).issubset(header):
        raise ValueError("Cabecera ACL incompleta")
    for row in rows:
        if None in row or None in row.values():
            raise ValueError("Fila ACL incompleta")
        flags = [row[k].strip().lower() for k in WRITE]
        if not set(flags) <= {"", "1", "0", "true", "false"}:
            raise ValueError("Permiso desconocido")
        if group and row[group].strip():
            continue
        if any(flag in {"1", "true"} for flag in flags):
            add("acl.global_write", "error", rows.line_num,
                "ACL sin grupo con permisos de escritura, creación o eliminación. Revisar alcance y rol.")


def _dynamic_sql(expr):
    if isinstance(expr, ast.JoinedStr):
        return True
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, (ast.Mod, ast.Add)):
        return True
    if (isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute)
            and expr.func.attr == "format"):
        return True
    return False


def _python(text, add, test_file):
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if (isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
                    and len(node.value.value) >= 8 and any(SENSITIVE.search(ast.unparse(t)) for t in targets)):
                add("secret.literal", "warning", node.lineno, "Revisar posible credencial literal sin mostrar su valor.")
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec"} and not test_file:
            add("code.exec", "error", node.lineno,
                f"Evitar {node.func.id}() dinámico en código del addon; usar lógica explícita o safe_eval acotado.")
            continue
        if not isinstance(node.func, ast.Attribute):
            continue
        method = node.func.attr
        if method == "sudo" and not test_file and not (node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value is False):
            add("security.sudo", "warning", node.lineno, "Justificar elevación y probar aislamiento de compañías.")
        if method == "execute" and not test_file and node.args and _dynamic_sql(node.args[0]):
            add("sql.dynamic", "warning", node.lineno,
                "Consulta SQL interpolada en execute(). Usar parámetros posicionales (%s, tupla) o odoo.tools.SQL.")
        if method == "route" and not test_file:
            kw = {k.arg: k.value for k in node.keywords if k.arg}
            auth = kw.get("auth")
            csrf = kw.get("csrf")
            if isinstance(auth, ast.Constant) and auth.value in {"none", "public"}:
                add("http.public_route", "warning", node.lineno,
                    f"Ruta HTTP con auth={auth.value!r}: validar entrada, autorización y límites de abuso.")
            if isinstance(csrf, ast.Constant) and csrf.value is False:
                add("http.csrf_disabled", "warning", node.lineno,
                    "Ruta HTTP con csrf=False: exigir firma, token o verificación explícita del origen.")
        if (method in {"run", "Popen", "call", "check_call", "check_output"} and not test_file
                and any(k.arg == "shell" and isinstance(k.value, ast.Constant) and k.value.value is True
                        for k in node.keywords)):
            add("code.exec", "error", node.lineno,
                "Evitar shell=True en subprocess; pasar argumentos como lista y validar entradas.")
        if method in {"info", "debug", "warning", "error", "exception", "critical"}:
            args = ast.unparse(node)
            if SENSITIVE.search(args) or re.search(r"\b(?:datas|raw|url|key)\b|\.name\b", args):
                add("log.sensitive", "warning", node.lineno, "Verificar que los registros omitan documentos, claves y URL firmadas.")
        if method in {"get", "post", "put", "request", "delete"} and ast.unparse(node.func.value) == "requests":
            if not any(k.arg == "timeout" for k in node.keywords):
                add("http.timeout", "warning", node.lineno, "Comprobar límite de tiempo y recuperación ante fallos.")


def security_review(root, version):
    findings = []
    filename = "."
    scanned = 0

    def add(rule, severity, line, message):
        findings.append(dict(rule=rule, severity=severity, file=filename, line=line, message=message))

    try:
        for _, filename, text in addon_sources(root, version, {".py", ".csv"}):
            scanned += 1
            try:
                if filename.endswith(".csv"):
                    _acl(text, add)
                else:
                    _python(text, add, "tests" in Path(filename).parts)
            except (ValueError, SyntaxError, RecursionError, csv.Error):
                add("control.incomplete", "error", None, "No se pudo analizar el archivo completo.")
    except (OSError, ValueError, RecursionError, RuntimeError):
        filename = "."
        add("control.incomplete", "error", None, "Revisar serie, manifiestos, límites, enlaces y permisos de lectura.")
    errors = sum(f["severity"] == "error" for f in findings)
    return {"ok": not errors, "series": f"{major_version(version)}.0", "scope": "static-python-acl-csv",
            "files": scanned, "findings": findings, "errors": errors, "warnings": len(findings) - errors,
            "runtime_validation": "not-run",
            "checks": ["Probar lectura y denegación con usuarios de mínimo privilegio y dos compañías.",
                       "Verificar elevaciones, reglas de registro y acceso a adjuntos desde cada ruta.",
                       "Simular fallos de integración y comprobar que los logs no revelan datos sensibles.",
                       "Exigir evidencia de auditoría del artefacto y de sus dependencias en CI."]}
