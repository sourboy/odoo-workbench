"""Prioritise existing Odoo checks and route each action to the relevant skill."""
from pathlib import Path

from .checksums import tree_hash
from .engineering import engineering_plan
from .odoo_graph import build_graph, summarize
from .inventory import inspect_project

SKILLS = {
    "source": "core/odoo_native_extension", "security": "business/odoo_security_introduction",
    "review": "core/odoo_review_audit", "permissions": "models/odoo_multi_company",
    "impact": "business/odoo_module_interaction", "load": "business/odoo_bigdata_patterns",
    "restore": "devops/odoo_migrations", "tests": "devops/odoo_testing_core",
    "release": "core/odoo_linting_cicd", "report": "views/odoo_reports",
    "storage": "models/odoo_transactions", "ux": "views/odoo_user_experience",
    "database": "business/odoo_sql_vs_orm", "debug": "devops/odoo_debugging"
}


def improvement_plan(result):
    actions = []
    def add(code, priority, title, detail):
        actions.append(dict(code=code, priority=priority, skill=SKILLS[code], title=title,
                            detail=detail, status="pending"))

    security = result["security"]
    evidence = set(result["required_evidence"])
    areas = {hit["area"] for hit in result["findings"]}
    if result["unresolved"] or result["source_problems"] or not result["checked"]:
        add("source", "P0", "Resolver las API pendientes",
            f"{len(result['unresolved'])} referencias pendientes. Revisar dependencias, firma y registro de cada serie.")
    if security["errors"] or security["warnings"]:
        add("security", "P0" if security["errors"] else "P1", "Revisar accesos y registros",
            f"{security['errors']} bloqueos y {security['warnings']} avisos. Justificar cada elevación y probar denegaciones.")
    errors = sum(row["severity"] == "error" for row in result["review"])
    if errors > security["errors"]:
        add("review", "P0", "Corregir los errores estáticos", "Repetir la revisión del manifiesto, Python y XML tras corregirlos.")
    if "filestore" in areas or "attachments" in evidence:
        add("storage", "P0", "Demostrar integridad de los adjuntos",
            "Reabrir el registro desde otra transacción, comparar contenido y permisos y ensayar una interrupción.")
    if areas & {"database", "recompute"} or "backfill" in evidence:
        add("database", "P0", "Acotar la escritura en base de datos",
            "Estimar filas, revisar el plan de consulta y probar un lote reanudable. Conciliar antes y después.")
    if "load" in evidence or "volume" in areas:
        add("load", "P1", "Medir el coste por lote",
            f"Volumen declarado · {result['declared_records'] or 'por medir'}. Comparar consultas, p95, memoria y bloqueos.")
    if not result["baseline"] or result["references"] or result["impact_chains"]:
        broken = sum(row["change"] != "definition" for row in result["references"])
        detail = (f"Revisar {broken} usos de contratos retirados o alterados y ejecutar sus pruebas."
                  if result["baseline"] else "Aportar la revisión anterior para detectar contratos retirados.")
        add("impact", "P0" if broken else "P1", "Comprobar consumidores", detail)
    if result["reports"] or "render" in evidence:
        add("report", "P1", "Renderizar los reportes afectados",
            "Comparar filas, totales, moneda y compañía con el mismo corte y el mismo rol.")
    if result["ui_files"]:
        add("ux", "P1", "Probar el recorrido de usuario",
            "Abrir desde el menú, validar permisos y estados vacíos, guardar y reabrir en pantalla estrecha.")
    if result["workflow"] == "fix":
        add("debug", "P1", "Aislar la causa", "Reproducir primero el fallo y un control sano con la misma serie y rol.")
    if "restore" in evidence:
        add("restore", "P0" if result["risk"] in ("critical", "high") else "P1",
            "Ensayar la recuperación", "Restaurar base y filestore de un mismo corte en una copia y verificar integridad.")
    add("permissions", "P1", "Verificar el aislamiento", "Probar lectura y escritura autorizadas y denegadas entre dos compañías.")
    add("tests", "P1", "Ejecutar instalación, actualización y regresión",
        f"{len(result['test_addons'])} módulos seleccionados. Registrar pruebas ejecutadas, omitidas y fallidas por serie.")
    add("release", "P2", "Cerrar con evidencia de CI",
        "Repetir el control de entrega con evidencia firmada del candidato y sus dependencias antes de desplegar.")
    return sorted(actions, key=lambda item: item["priority"])


def analyze(result, *, graphify=False, dashboard=None, vault=None, online=False):
    """Read-only unless a person selects a local output explicitly through the CLI."""
    root = Path(result["scope"])
    series = result["series"]
    graph = build_graph(root, series, graphify)
    addons = inspect_project(root, _review=True)["addons"]
    missing = sum(item["rule"] == "tests.discovery" for item in result["review"])
    if tree_hash(root) != result["candidate"]:
        raise ValueError("Cambió el candidato mientras se generaba el mapa. Repite la revisión.")
    flow = {"workflow": result["workflow"], "steps": result["workflow_steps"]}
    task = "adjuntos" if "attachments" in result["required_evidence"] else ""
    summary = {"series": series, "risk": result["risk"], "graph": summarize(graph),
               "security": result["security"], "actions": result["actions"],
               "coverage": {"addons": len(addons), "with_tests": len(addons) - missing, "runtime": "not-run"}}
    result.update(graph=summary["graph"], coverage=summary["coverage"],
                  engineering=engineering_plan(task, series, flow, result["declared_records"] or 0))
    if online:
        from .context_docs import documentation
        result["documentation"] = documentation(series, result["checked"], online=True)
    if dashboard:
        from .dashboard import render_dashboard
        from .odoo_graph import private_output
        html = render_dashboard(graph, summary)
        with private_output(dashboard, root, ".html") as file:
            file.write(html)
        result["dashboard"] = True
    if vault:
        from .obsidian_report import publish_note
        if Path(vault).expanduser().resolve().is_relative_to(root):
            raise ValueError("Elige una bóveda fuera del proyecto.")
        result["obsidian"] = publish_note(vault, summary)
    return result
