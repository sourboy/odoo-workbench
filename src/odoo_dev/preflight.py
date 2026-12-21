"""Developer feedback from the same checks as CI. Cannot approve a release."""
from .acceptance import acceptance_cases
from .gate import assess_candidate


def preflight(project, version="", **options):
    root, request, risks, review, native, blockers = assess_candidate(project, version, **options)
    missing = []
    for tree, checks in (("candidate", native["checks"]),
                         ("previous", native.get("migration", {}).get("previous_checks", []))):
        missing.extend({**row, "tree": tree} for row in checks if row["status"] != "found")
    concerns = list(risks["warnings"])
    if not request["baseline"]:
        concerns.append("Sin comparación anterior. No se detectan retiradas. Compara con --base COMMIT o --before RUTA.")
    if not native["checked"]:
        concerns.append("Sin referencias literales comprobables. Revisar métodos dinámicos y registro real.")
    if risks["level"] in ("critical", "high"):
        blockers.append("Riesgo alto o crítico. Mitigar, ensayar y obtener revisión independiente.")
    if any(hit["change"] != "definition" for hit in risks["references"]):
        blockers.append("Hay consumidores de contratos retirados o modificados. Comprobar cada uno con pruebas.")
    result = {
        "ok": not blockers, "scope": str(root), "series": request["series"],
        "release_status": "blocked", "runtime_validation": "not-run",
        "workflow": request["workflow"], "workflow_steps": request["steps"], "declared_records": risks["declared_records"],
        "previous_series": request["from"], "previous_source_sha256": request["previous_source"],
        "candidate": request["candidate"], "baseline": request["baseline"],
        "checked": native["checked"], "source_sha256": native["files_sha256"],
        "unresolved": missing, "source_problems": native["problems"] + native.get("migration", {}).get("previous_issues", []),
        "review": review["findings"], "security": review["security"], "errors": blockers, "warnings": concerns,
        "risk": risks["level"], "findings": risks["findings"], "steps": risks["steps"],
        "changes": risks["changes"], "impact_chains": risks["impact_chains"],
        "references": risks["references"], "reports": risks["report_candidates"],
        "ui_files": risks["ui_files"], "test_addons": request["test_addons"], "required_evidence": request["checks"],
    }
    result["acceptance_cases"] = acceptance_cases(result)
    from .improvements import improvement_plan
    result["actions"] = improvement_plan(result)
    return result


def preflight_git(project, version, ref, **options):
    from .git_base import git_baseline
    from .workspace import review_scope
    root, _, _, _ = review_scope(project, version, options.get("source"))
    with git_baseline(root, ref) as (commit, previous):
        return {"base_commit": commit, **preflight(project, version, before=previous, **options)}


def summary(result):
    levels = {"low": "bajo", "medium": "medio", "high": "alto", "critical": "crítico"}
    refs = "referencia" if result["checked"] == 1 else "referencias"
    rows = [f"Odoo {result['series']} · Revisión de {result['scope']}",
            f"Riesgo {levels[result['risk']]} · {result['checked']} {refs} de destino · "
            f"{len(result['unresolved'])} sin resolver en total"]
    if result.get("base_commit"):
        rows.append("Comparado con " + result["base_commit"])
    for row in result["unresolved"][:12]:
        tree = "anterior" if row["tree"] == "previous" else "actual"
        rows.append(f"Sin verificar · {tree} · {row['addon']}/{row.get('use_file')}:{row.get('use_line') or '?'} · "
                    f"{row['model']}.{row['name']} ({row['kind']})")
    for row in (result["review"] + result["findings"])[:15]:
        severity = levels.get(row["severity"], {"warning": "aviso"}.get(row["severity"], row["severity"]))
        where = row["file"] + (f":{row['line']}" if row.get("line") else "")
        rows.append(f"{severity.capitalize()} · {where} · {row['message']}")
    for hit in result["references"][:10]:
        rows.append(f"Revisar uso de {hit['symbol']} en {hit['file']}:{hit['line']}")
    for msg in result["source_problems"] + result["errors"] + result["warnings"]:
        rows.append(msg if msg.startswith("Revisar ") else "Revisar · " + msg)
    for actions in result["steps"].values():
        rows.extend("  · " + task for task in actions)
    rows.append("Probar instalación y actualización de " + (", ".join(result["test_addons"]) or "módulos por determinar"))
    if result["reports"]:
        rows.append("Revisar reportes de " + ", ".join(result["reports"]))
    if result["ui_files"]:
        rows.append("Probar la interfaz desde el menú hasta el resultado con roles reales, teclado, pantalla estrecha y datos representativos.")
    for case in result["acceptance_cases"]:
        rows.append(f"Prueba pendiente · {case['action']} → {case['expected']}")
    if "graph" in result:
        graph, cov = result["graph"], result["coverage"]
        rows.append(f"Mapa · {graph['nodes']} elementos · {graph['edges']} relaciones · {cov['with_tests']}/{cov['addons']} módulos con archivos de prueba")
        for item in result["actions"]:
            rows.append(f"{item['priority']} · {item['title']} · {item['detail']} · {item['skill']}")
        if result.get("dashboard"):
            rows.append("Mapa interactivo guardado en el archivo solicitado.")
        if result.get("obsidian"):
            rows.append("Nota anónima · " + result["obsidian"]["note"])
        if result.get("documentation"):
            rows.append("Context7 · " + result["documentation"]["status"])
    rows.append("Hay bloqueos en el código." if not result["ok"] else "Sin bloqueos estáticos en el alcance revisado.")
    rows.extend(("Evidencias pendientes en CI · " + ", ".join(result["required_evidence"]),
                 "Producción bloqueada. Sin pruebas en ejecución ni aprobación. Usa --json para el detalle completo."))
    return "\n".join(rows)
