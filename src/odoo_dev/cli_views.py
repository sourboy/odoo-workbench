"""Concise human summaries. Keep the complete public results available via --json."""
import re

from .agent_output import compact_plan
from .console import Screen
from .workflows import FLOWS, show_workflow
from .preflight import summary as preflight_summary
from .risk import risk_summary
from .ux import ux_summary


def _doctor(ui, data):
    ui.banner("Instalación")
    ui.badge("CATÁLOGO VERIFICADO" if data["ok"] else "REVISAR CATÁLOGO", "good" if data["ok"] else "bad")
    ui.pair("Producto", f"{data.get('product', 'Odoo Workbench')} {data.get('version', '')}".strip())
    ui.pair("Contenido", f"{data['skills']} guías · {data['reviewed_documents']} documentos revisados")
    ui.pair("Motor", f"Python {data['python']} · {data['operations']} operaciones")
    if data.get("surfaces"):
        ui.heading("Superficies integradas")
        labels = {"cli": "Terminal CLI", "panel": "Panel Owl 3", "skills": "Guías / Skills", "mcp": "Servidor MCP"}
        for key, label in labels.items():
            ready = data["surfaces"].get(key)
            ui.pair(label, "Disponible" if ready else "Opcional sin instalar ([mcp])")
    ui.heading("Componentes opcionales")
    for name, present in data["adapters_installed"].items():
        ui.pair(name.upper(), "Paquete disponible" if present else "Paquete sin instalar")
    for issue in data["errors"]:
        ui.line(issue)
    ui.line("La presencia de un paquete no confirma una conexión activa.")
    ui.heading("Consultar fuentes")
    ui.line("odoo-dev sources", color="1;36")


def _sources(ui, data):
    ui.banner("Fuentes locales")
    ui.line("Rutas registradas" if data["registered"] else "Rutas detectadas sin registrar")
    for series, path in data["sources"].items():
        ui.pair(series, path, 11)
    if not data["sources"]:
        ui.line("No se encontró una fuente para la selección actual.")
    if data["missing"]:
        ui.pair("Sin registrar", ", ".join(data["missing"]))
    for issue in data["problems"]:
        ui.line(issue)
    ui.heading("Registrar una carpeta")
    ui.line("odoo-dev sources RUTA --register", color="1;36")
    ui.line("Usa una raíz de Odoo o la carpeta que contiene varias series.")


def _design(ui, data):
    ui.banner("Etapas de desarrollo")
    ui.line(FLOWS[data["flujo"]][0])
    if data["conteo"]:
        ui.pair("Volumen", f"{data['conteo']:,} registros")
    for number, stage in enumerate(data["etapas"], 1):
        ui.heading(f"{number:02d}   {stage['accion']}")
        ui.line(stage["aceptacion"])
        ui.pair("Evidencia", stage["evidencia"], 15)
        ui.pair("Guía", stage["skill"], 15)
    ui.heading("Controles")
    if data["pendiente"]:
        ui.line("Faltan en este flujo · " + ", ".join(data["pendiente"]))
    ui.line(data["politica"])


def _plan(ui, data):
    engineering = data.get("engineering")
    if engineering:
        data = compact_plan(data)
    ui.banner("Plan de trabajo")
    ui.badge("DISEÑO · PENDIENTE DE VALIDACIÓN", "info")
    flow = data["workflow"]
    ui.pair("Odoo", data["version"] or "Serie por confirmar")
    ui.pair("Flujo", FLOWS[flow["workflow"]][0])
    ui.pair("Etapas", " → ".join(flow["steps"]))
    ui.heading("Antes de programar")
    for label, key in (("Pregunta", "question"), ("Alternativa", "alternative"), ("Caso límite", "counterexample")):
        ui.pair(label, data["challenge"][key])
    if data["reuse"]:
        ui.pair("Evaluar", ", ".join(data["reuse"]))
    if data["ux"]["view"]:
        ui.pair("Vista", data["ux"]["view"])
    if data["ux"]["widgets"]:
        ui.pair("Widgets", ", ".join(data["ux"]["widgets"]))
    ui.heading("Prueba de regresión")
    ui.line(data["challenge"]["red"])
    if data["skills"]:
        ui.heading("Guías por área")
        for path in data["skills"]:
            ui.line("odoo-dev read " + path + (" -v " + data["version"] if data["version"] else ""), color="1;36")
    ui.line()
    ui.line("Queda pendiente verificar fuentes, permisos y pruebas antes de entregar.")
    if engineering:
        _design(ui, engineering)
    else:
        ui.line("Añade --full para consultar todas las etapas y su evidencia.")


def _debug(ui, data):
    ui.banner("Diagnóstico")
    ui.pair("Odoo", data["series"] or "Serie por confirmar")
    ui.heading("Hipótesis y control")
    for i, key in enumerate(("control", "disproof", "stop"), 1):
        ui.pair(f"{i:02d}", data["experiment"][key], 8)
    ui.heading("Referencias")
    for path in data["references"]:
        ui.line(f"odoo-dev read {data['skill']} --reference {path}", color="1;36")
    if data["case_checks"]:
        ui.line("Casos relacionados · " + ", ".join(case["id"] for case in data["case_checks"]))


def _graph(ui, data):
    ui.banner("Dependencias")
    ui.pair("Mapa", f"{data['nodes']} elementos · {data['edges']} relaciones")
    ui.pair("Origen", f"{data['confidence'].get('EXTRACTED', 0)} extraídas · {data['confidence'].get('INFERRED', 0)} inferidas")
    if "communities" in data:
        ui.pair("Graphify", f"{data['communities']} grupos")
    if "symbol" in data:
        ui.heading(data["symbol"])
        ui.line(f"{data['affected']} consumidores posibles")
        for row in data["relations"][:12]:
            tag = " · inferida" if row["confidence"] == "INFERRED" else ""
            ui.line(f"{row['source']} → {row['target']}{tag}")
        if data["total_relations"] > 12:
            ui.line("Usa --json para ver hasta 120 relaciones.")
    if data.get("exported"):
        ui.line("Mapa privado guardado.")
    ui.line(data["scope"])


_REVIEW_TITLES = {
    "review": "Revisión estática",
    "style": "Estilo OCA",
    "security": "Revisión de seguridad",
    "validate-addon": "Validación de módulo",
}


def _review(ui, data, *, title="Revisión estática"):
    ui.banner(title)
    ui.badge("REVISAR" if not data["ok"] else "ANÁLISIS COMPLETADO", "bad" if not data["ok"] else "info")
    issues = data["findings"]
    errors = sum(i["severity"] == "error" for i in issues)
    scanned = data.get("files")
    files_part = f"{scanned} archivos · " if isinstance(scanned, int) else ""
    ui.line(f"{files_part}{errors} errores · {len(issues) - errors} avisos · Pruebas sin ejecutar")
    ui.line("Solo archivos actuales. Para comparar cambios usa analyze con --before. Entrega pendiente.")
    if not data["ok"]:
        ui.heading("Requiere corrección o revisión")
    for row in sorted(issues, key=lambda i: i["severity"] != "error")[:12]:
        ui.heading(f"{row['file']} · {row.get('line') or '—'} · {row['rule']}")
        ui.line(row["message"])
    if len(issues) > 12:
        ui.line(f"Quedan {len(issues)-12} hallazgos. Usa --json para verlos todos.")
    if data.get("checks"):
        ui.heading("Validación pendiente")
        for check in data["checks"]:
            ui.line("· " + check)


def _scaffold(ui, data):
    from pathlib import Path
    ui.banner("Nuevo módulo")
    is_preview = bool(data.get("dry_run"))
    ui.badge("VISTA PREVIA" if is_preview else "MÓDULO CREADO", "info" if is_preview else "good")
    raw_path = data.get("path", "")
    display_path = raw_path
    try:
        rel_p = Path(raw_path).resolve().relative_to(Path.cwd().resolve())
        display_path = str(rel_p)
    except (OSError, ValueError):
        pass
    ui.pair("Carpeta", display_path)
    if data.get("series"):
        ui.pair("Odoo", data["series"])
    files = data.get("files", [])
    ui.pair("Archivos", f"{len(files)} archivos " + ("planificados" if is_preview else "creados"))
    for rel in files:
        ui.line("· " + rel, indent=4)
    if not is_preview and display_path:
        ver = f" -v {data['series'].split('.')[0]}" if data.get("series") else ""
        ui.heading("Siguientes pasos")
        ui.line(f"odoo-dev review {display_path}{ver}", color="1;36")
        ui.line(f"odoo-dev style {display_path}{ver}", color="1;36")


def _workspace(ui, data):
    if not isinstance(data, dict) or "example" not in data:
        ui.banner("Espacio de trabajo")
        ui.line(str(data))
        return
    ui.banner("Espacio de trabajo")
    series_list = data.get("series") or ()
    ui.pair("Versiones", ", ".join(series_list) if isinstance(series_list, (list, tuple)) else str(series_list))
    sources = data.get("sources") or {}
    ui.pair("Fuentes locales", ", ".join(sorted(sources)) if sources else "Sin registrar (puedes usar --docker)")
    if data.get("hub"):
        ui.pair("Hub activo", data["hub"])
    ui.heading("Crear tu primer proyecto")
    ui.pair("En esta carpeta", data["example"], 21)
    ui.pair("Con nombre", data["example_named"], 21)
    ui.pair("Multi-proyecto", data["example_hub"], 21)
    ui.pair("Guía paso a paso", data["guide"], 21)


def _inspect(ui, data):
    ui.banner("Inventario local")
    ui.line(f"{data['addon_count']} módulos · Las versiones del manifiesto son orientativas.")
    for addon in data["addons"]:
        ui.pair(addon["name"], addon["series_hint"] or "Sin serie declarada")
        for info in addon.get("models", []):
            names = info.get("_name") or info.get("_inherit") or []
            ui.pair("  " + ", ".join(names), ", ".join(info["fields"]) or "Sin campos declarados")
        if addon.get("views"):
            ui.pair("  Vistas", ", ".join(addon["views"]))
    for problem in data["problems"]:
        ui.line(problem)
    if data["duplicate_names"]:
        ui.pair("Duplicados", ", ".join(data["duplicate_names"]))
    if data["mixed_series"]:
        ui.line("Hay más de una serie en la carpeta.")
    if data.get("omitted_addons"):
        ui.line("Usa --full para incluir todos los módulos.")


def _search(ui, data):
    ui.banner("Guías relacionadas")
    matches = re.findall(r"^- `([^`]+)` — (.+)$", data, re.M)
    if not matches:
        ui.line("Sin coincidencias. Busca por modelo, función o síntoma.")
    for name, description in matches:
        ui.heading(name)
        ui.line(description)
    if matches:
        ui.heading("Abrir la primera guía")
        ui.line("odoo-dev read " + matches[0][0], color="1;36")


def _tools(ui, data):
    ui.banner("Operaciones de consulta")
    ui.line(f"{len(data)} operaciones. Usa --json para ver la firma completa.")
    for i, name in enumerate(data, 1):
        ui.pair(f"{i:02d}", name, 8)
    ui.heading("Ejemplo")
    ui.line("odoo-dev call list_skills", color="1;36")


def _reuse(ui, data):
    ui.banner("Módulos candidatos")
    ui.line("Consulta sin conexión · Odoo " + (data["series"] or "por confirmar"))
    if not data["candidates"]:
        ui.line("Sin coincidencias verificadas para esta serie. El catálogo es parcial.")
    for row in data["candidates"]:
        ui.heading(row["addon"])
        ui.line(row["purpose"])
        ui.line(row["repository"])
        ui.line(row["fit_check"])
    if data["unresolved_or_excluded"]:
        ui.pair("Sin validar", len(data["unresolved_or_excluded"]))
    ui.line("Comprueba dependencias, licencia e integración antes de elegir.")


def _gate(ui, data):
    ui.banner("Control de entrega")
    ui.badge("Controles superados" if data["ok"] else "Entrega bloqueada", "good" if data["ok"] else "bad")
    for title, key in (("Bloqueos", "errors"), ("Fuentes", "source_problems"), ("Avisos", "warnings")):
        if data[key]:
            ui.heading(title)
            for item in data[key]:
                ui.line("· " + item)
    ui.pair("Referencia CI", data["fingerprint"])
    ui.line("Usa --json para consultar la solicitud completa de evidencia.")


def _lab(ui, data):
    ui.banner("Laboratorio")
    ui.pair("Módulo", data["addon"] + " · Odoo " + data["series"])
    ui.pair("Imágenes", ", ".join(data["images"]))
    if data["dependencies"]:
        ui.pair("Dependencias", ", ".join(data["dependencies"]))
    if "static_review" in data:
        ui.line("Pruebas bloqueadas por la revisión estática. Consulta los hallazgos con --json.")
    elif data["runtime_validation"] == "not-run":
        ui.heading("Vista previa · Sin ejecución")
        ui.line("Se probarán la instalación y la actualización en contenedores temporales.")
        ui.line("Solo para código de confianza, añade --run al comando.")
    for step in data.get("results", []):
        ui.pair("Instalación" if step["stage"] == "install" else "Actualización",
                f"{step['tests'] or 0} pruebas · " + ("Correcto" if step["ok"] else "Revisar"))
        for name in step["failed_tests"]:
            ui.line(name)
        for line in step.get("error_summary", [])[:3]:
            ui.line("· " + line, indent=4)


def _summary(title, body, data):
    ui = Screen()
    ui.banner(title)
    if data.get("release_status") == "blocked":
        ui.badge("ENTREGA BLOQUEADA", "bad")
    if "coverage" in data:
        coverage = data["coverage"]
        ui.pair("Archivos de test", f"{coverage['with_tests']} de {coverage['addons']} módulos · Sin ejecución")
        ui.pair("Prioridades", "   ".join(f"{level} · {sum(a['priority'] == level for a in data['actions'])}"
                                        for level in ("P0", "P1", "P2")))
        ui.heading("Hallazgos")
    for line in body.splitlines():
        if line.startswith(("Pasos recomendados", "Pruebas en Odoo", "Flujo elegido", "Mapa ·")):
            ui.heading(line)
        elif line.startswith(("P0 ·", "P1 ·", "P2 ·")):
            level, _, detail = line.partition(" · ")
            ui.line(level + "  " + detail, color={"P0": "1;31", "P1": "1;33", "P2": "36"}[level])
        elif line.startswith(("Producción bloqueada", "Sin verificar")):
            ui.line(line, color="1;33")
        else:
            ui.line(line.strip(), indent=4 if line.startswith("  ") else 2)
    return str(ui)


def _verification(data):
    from .native import verification_summary
    text = verification_summary(data)
    if data.get("documentation"):
        text += "\nContext7 · " + data["documentation"]["status"]
        for ref in data["documentation"]["references"]:
            text += "\n  · " + ref["summary"] + " " + ref.get("url", "")
    return text


def impact_summary(result):
    """Human view. Keep machine evidence, including all candidates, in --json."""
    base = result.get("base_commit", "carpeta anterior")[:16]
    rows = [f"Odoo {result['series']} · Comparación con {base}"]
    statuses = {"added": "nuevo", "modified": "modificado", "removed": "eliminado"}
    if not result["changes"]:
        rows.append("Sin cambios en los archivos de addons analizados.")
    for name, change in result["changes"].items():
        rows.append(f"  {name} · {statuses[change['status']]} · {len(change['files'])} archivo(s)")
    for chain in result["impact_chains"].values():
        if len(chain) > 1:
            rows.append("  " + " → ".join(chain))
    if result["test_addons"]:
        rows.append("Probar " + ", ".join(result["test_addons"]))
    for files in result["report_candidates"].values():
        rows.extend(f"  Revisar reporte o plantilla · {f}" for f in files)
    labels = {"removed": "retirado", "signature_or_type": "cambio de firma o tipo", "definition": "modificado"}
    for hit in result["references"][:20]:
        rows.append(f"  {hit['file']}:{hit['line']} · posible uso de {hit['symbol']} ({labels[hit['change']]})")
    if len(result["references"]) > 20:
        rows.append("Ver todas las coincidencias con --json.")
    if result["dependencies_outside_scan"]:
        rows.append("Dependencias externas al análisis · " + ", ".join(result["dependencies_outside_scan"]))
    rows.extend(f"Aviso · {msg}" for msg in result["warnings"])
    rows.extend(f"Error · {msg}" for msg in result["errors"])
    for check in result.get("results", []):
        for stage in check.get("results", []):
            status = "OK" if stage["ok"] else "FALLO"
            cases = ", ".join(stage["failed_tests"]) or str(stage["tests"] or 0) + " prueba(s)"
            rows.append(f"  {check['addon']} · {stage['stage']} · {status} · {cases}")
        if check.get("error"):
            rows.append(f"  {check['addon']} · {check['error']}")
        if check.get("static_review"):
            rows.append(f"  {check['addon']} · Revisión estática fallida. Ver hallazgos con --json.")
    status = {"not-run": "sin ejecutar", "passed": "superadas", "failed": "fallidas o incompletas"}
    rows.append("Pruebas en Odoo · " + status[result["runtime_validation"]])
    if not result["ok"]:
        rows.append("Verificación pendiente de corrección o revisión.")
    return "\n".join(rows)


SUMMARIES = {
    "verify": ("Comprobación de API", _verification),
    "workflow": ("Flujos de trabajo", show_workflow),
    "ux": ("Navegación y vistas", ux_summary),
    "preflight": ("Revisión previa", preflight_summary),
    "analyze": ("Análisis del proyecto", preflight_summary),
    "impact": ("Impacto del cambio", impact_summary),
    "risk": ("Riesgo del cambio", risk_summary),
}


def summary_text(action, data, human):
    title, render = SUMMARIES[action]
    body = render(data)
    return _summary(title, body, data).rstrip() if human else body


def _install(ui, data):
    ui.banner("Asistentes")
    labels = {"linked": "Vinculada al proyecto", "current": "Ya está al día", "conflict": "Revisar",
              "would_install": "Se instalaría", "would_update": "Se actualizaría",
              "installed": "Instalada", "updated": "Actualizada"}
    if data["status"] == "cli_ready":
        ui.badge("CLI LISTA", "good")
        ui.pair("Detectados", ", ".join(data["detected"]) or "Ninguno")
        ui.line("Para configurar una serie y un flujo en tu proyecto usa odoo-dev init . -v 19.")
        ui.line("Consulta odoo-dev setup para localizar fuentes y odoo-dev docs para empezar.")
        ui.line(data["next"], color="1;36")
        return
    if data["status"] == "empty":
        ui.line("No se encontraron guías en este ámbito. Consulta odoo-dev install --help.")
        return
    for row in data.get("results", [data]):
        ui.pair(row["agent"], labels[row["status"]])
        ui.line(row.get("path", row.get("error", "")), indent=4)
    if data.get("status") == "preview":
        ui.line("Vista previa sin cambios.")
    ui.line("Consulta la guía con odoo-dev instructions.")


def _init(ui, data):
    ui.banner("Perfil del proyecto")
    ui.badge({"current": "PERFIL EXISTENTE", "created": "PERFIL CREADO",
              "would_create": "VISTA PREVIA"}[data["status"]], "info")
    ui.pair("Odoo", data["series"])
    ui.pair("Flujo", "Según la tarea" if data["workflow"] == "auto" else FLOWS[data["workflow"]][0])
    if data["steps"]:
        ui.pair("Pasos", " → ".join(data["steps"]))
    ui.pair("Archivo", data["path"])
    ui.line("Puedes usar -v para otra serie o --no-project para ignorar el perfil.")
    ui.line('odoo-dev plan "Reporte de ventas"', color="1;36")


def details(action, data):
    """Readable fallback for nested, infrequent reports."""
    ui = Screen()
    ui.banner(action)
    labels = {"files": "Archivos", "path": "Destino", "series": "Serie", "installed": "Instalado",
              "status": "Estado", "missing": "Pendientes", "sources": "Fuentes", "workflow": "Flujo",
              "steps": "Pasos", "options": "Opciones", "enabled": "Series activas"}

    def show(key, value, level=0):
        if value is None or value == [] or value == {}:
            return
        label = labels.get(key, key.replace("_", " "))
        if isinstance(value, (dict, list)):
            ui.line(label, 2 + level * 2, color="1;35")
            for k, item in (value.items() if isinstance(value, dict) else enumerate(value, 1)):
                show(str(k), item, level + 1)
        else:
            label = "  " * level + label
            ui.pair(label, ("Sí" if value else "No") if isinstance(value, bool) else value)

    for name, value in data.items():
        if name not in ("dry_run", "skipped"):
            show(name, value)
    return str(ui)


def _ask(ui, data):
    ui.banner("Asistente local (Ollama)")
    if data.get("status") == "preview":
        ui.badge("VISTA PREVIA · SIN CONSULTAR OLLAMA", "info")
    else:
        ui.badge("ORIENTATIVO · VERIFICAR EN ODOO", "info")
    ui.pair("Odoo", data.get("series") or "Serie por confirmar")
    ui.pair("Modelo", f"{data.get('model', '')} ({data.get('host', '')})")
    if data.get("answer"):
        ui.heading("Sugerencia")
        for line in data["answer"].splitlines():
            ui.line(line)
    elif data.get("challenge"):
        ui.heading("Evidencia preparada")
        ui.pair("Enfoque", data.get("approach", ""))
        ui.pair("Contraste", data["challenge"].get("question", ""))
    if data.get("skills"):
        ui.heading("Guías base utilizadas")
        series = data.get("series") or ""
        for path in data["skills"]:
            ui.line("odoo-dev read " + path + (" -v " + series if series else ""), color="1;36")
    if data.get("note"):
        ui.line()
        ui.line(data["note"])


def _probe(ui, data):
    ui.banner("Inspección en vivo (solo lectura)")
    if "profiles" in data:
        ui.pair("Archivo", data.get("path", ""))
        if not data["profiles"]:
            ui.line("No hay perfiles guardados. Usa odoo-dev probe profile add dev19 --url ... --db ... --token-env ODOO_API_KEY")
            return
        for row in data["profiles"]:
            token = "token listo" if row.get("token_present") else f"falta ${row.get('token_env', '')}"
            ui.pair(row["name"], f"{row['url']} · DB {row['database']} · {row['protocol']} · {token}")
        return
    if data.get("status") == "preview":
        ui.badge("VISTA PREVIA · SIN CONEXIÓN", "info")
    elif data.get("ok"):
        ui.badge("SOLO LECTURA", "good")
    ui.pair("Destino", f"{data.get('url', '')} · DB {data.get('database', '')}")
    if data.get("server_version"):
        ui.pair("Servidor", f"Odoo {data['server_version']} ({data.get('protocol_used', '')})")
    if data.get("model"):
        ui.pair("Modelo", data["model"])
    if data.get("fields"):
        ui.heading(f"Campos ({data.get('count', len(data['fields']))})")
        for f in data["fields"][:30]:
            rel = f" → {f['relation']}" if f.get("relation") else ""
            ui.pair(f["name"], f"{f['type']}{rel} · {f.get('string', '')}")
    if data.get("modules") and isinstance(data["modules"][0], dict):
        ui.heading(f"Módulos ({data.get('count', len(data['modules']))})")
        for m in data["modules"][:30]:
            ui.pair(m.get("name", ""), f"{m.get('state', '')} · {m.get('installed_version', '')}")
    if data.get("arch"):
        ui.heading(f"Vista {data.get('view_type', '')} (id={data.get('view_id', '?')})")
        for line in data["arch"].splitlines()[:40]:
            ui.line(line)
    if data.get("records"):
        ui.heading(f"Registros ({data.get('count', len(data['records']))})")
        for rec in data["records"][:20]:
            ui.line(str(rec))


def _stack(ui, data):
    ui.banner("Stack reproducible")
    if "findings" in data:
        ui.badge("STACK COHERENTE" if data.get("ok") else "DERIVA O BLOQUEO", "good" if data.get("ok") else "bad")
        ui.pair("Odoo", data.get("series", ""))
        ui.pair("Revisados", f"{data.get('repositories_checked', 0)} repositorios · {data.get('addons_checked', 0)} addons")
        for f in data["findings"]:
            ui.pair(f["rule"], f"[{f['severity']}] {f['file']} · {f['message']}")
        return
    status_label = {
        "created": "CREADO",
        "locked": "COMMITS FIJADOS",
        "exported": "PAQUETE EXPORTADO",
        "would_create": "VISTA PREVIA",
        "would_lock": "VISTA PREVIA",
        "would_export": "VISTA PREVIA",
    }.get(data.get("status", ""), "OK")
    ui.badge(status_label, "good" if data.get("status") in ("created", "locked", "exported") else "info")
    ui.pair("Odoo", data.get("series", ""))
    if data.get("base_image"):
        ui.pair("Imagen base", data["base_image"])
    if data.get("archive"):
        if data.get("profile"):
            db_mode = "PostgreSQL en Compose" if data.get("include_db") else "PostgreSQL separado (TLS)"
            ui.pair("Perfil", f"{data['profile']} · {db_mode}")
        if data.get("sizing"):
            o = data["sizing"]["odoo"]
            p = data["sizing"]["postgresql"]
            ui.pair(
                "Dimensionamiento",
                f"workers={o['workers']} · cron={o['max_cron_threads']} · db_maxconn={o['db_maxconn']} · "
                f"PG shared_buffers={p['shared_buffers']} / max_conn={p['max_connections']}",
            )
        if data.get("security_gate"):
            sg = data["security_gate"]
            gate_txt = "Omitida" if sg.get("skipped") else f"OK ({sg.get('addons_checked', 0)} módulos, {sg.get('warnings', 0)} avisos)"
            ui.pair("Puerta seguridad", gate_txt)
        ui.pair("Comprimido", data["archive"])
        ui.pair("Plantilla .env", data.get("env_file", ""))
        extras = [lbl for flag, lbl in ((data.get("with_ci"), "CI/CD"), (data.get("with_k8s"), "Kubernetes")) if flag]
        extra_str = f" · Extras: {', '.join(extras)}" if extras else ""
        ui.pair("Contenido", f"{data.get('addon_count', 0)} módulo(s) · {data.get('files_packaged', 0)} archivo(s){extra_str}")
        ui.pair("Imagen", "Multi-stage (runtime sin compiladores ni caché pip)")
        ui.pair("Configuración", "Python en runtime (tmpfs + /run/secrets, .env redeployable sin sed)")
        if data.get("config_saved"):
            ui.pair("Preferencias", "Guardadas en .odoo-dev-deploy.json (sin secretos)")
        if data.get("archive_sha256"):
            ui.pair("SHA-256", data["archive_sha256"][:16] + "…")
    elif data.get("path"):
        ui.pair("Archivo", data["path"])
    for repo in data.get("repositories", []):
        sha = (repo.get("commit") or "sin git")[:12]
        ui.pair(f"{repo['kind']}/{repo['name']}", f"{repo['path']} · {sha}")
    for warn in data.get("warnings", []):
        ui.line("Aviso · " + warn, color="1;33")
    if data.get("dockerfile"):
        ui.heading("Dockerfile")
        for line in data["dockerfile"].splitlines():
            ui.line(line)


def _maintain(ui, data):
    ui.banner("Mantenimiento local")
    action = data.get("action", "")
    if action == "i18n":
        ui.badge("TRADUCCIONES OK" if data.get("ok") else "REVISAR TRADUCCIONES", "good" if data.get("ok") else "bad")
        ui.pair("Addons", str(data.get("addons_checked", 0)))
        for f in data.get("findings", [])[:20]:
            ui.pair(f["rule"], f"[{f['severity']}] {f['file']} · {f['message']}")
        return
    if action == "snapshot-verify":
        ui.badge("RESPALDO ÍNTEGRO" if data.get("ok") else "RESPALDO INCOMPLETO O ALTERADO",
                 "good" if data.get("ok") else "bad")
        ui.pair("Base", f"{data.get('database', '')} (Odoo {data.get('series', '')})")
        ui.pair("Archivos OK", str(data.get("verified_files", 0)))
        for f in data.get("findings", []):
            ui.pair(f["rule"], f"{f['file']} · {f['message']}")
        return
    status = data.get("status", "")
    ui.badge({"preview": "VISTA PREVIA", "up_to_date": "SIN CAMBIOS",
              "completed": "COMPLETADO", "failed": "FALLIDO"}.get(status, "OK"),
             "good" if status in ("up_to_date", "completed") else "bad" if status == "failed" else "info")
    ui.pair("Base", f"{data.get('database', '')} (Odoo {data.get('series', '')} · {data.get('mode', '')})")
    if data.get("addons"):
        ui.pair("Módulos", ", ".join(data["addons"]))
    if data.get("command"):
        ui.heading("Comando")
        ui.line(" ".join(data["command"]), color="1;36")
    if data.get("steps"):
        ui.heading("Pasos coordinados (BD + filestore)")
        for step in data["steps"]:
            ui.line(" ".join(step), color="1;36")
    if data.get("note"):
        ui.line()
        ui.line(data["note"])


VIEWS = {"install": _install, "update": _install, "init": _init, "test": _lab, "gate": _gate, "reuse": _reuse,
         "doctor": _doctor, "design": _design, "plan": _plan, "debug": _debug, "ask": _ask, "probe": _probe,
         "stack": _stack, "maintain": _maintain, "scaffold": _scaffold, "workspace": _workspace,
         "sources": _sources, "security": _review, "style": _review, "review": _review, "validate-addon": _review,
         "graph": _graph, "inspect": _inspect, "search": _search, "tools": _tools}


def present(action, result, *, stream=None):
    ui = Screen(stream)
    if isinstance(result, dict) and "error" in result:
        ui.banner("No se completó la consulta")
        ui.line(result["error"])
        if action == "test" and "addon" in result:
            _lab(ui, result)
        if result.get("release_status") == "blocked":
            ui.line("Entrega bloqueada.")
        ui.heading("Consultar opciones y ejemplos")
        ui.line(f"odoo-dev help {action}", color="1;36")
    elif action in _REVIEW_TITLES:
        _review(ui, result, title=_REVIEW_TITLES[action])
    elif action == "workspace" and isinstance(result, str):
        return result if result.endswith("\n") else result + "\n"
    else:
        VIEWS[action](ui, result)
    return str(ui)
