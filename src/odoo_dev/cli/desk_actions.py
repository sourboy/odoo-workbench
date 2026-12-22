"""Operations used by the interactive desk. Never execute user-provided commands."""
from __future__ import annotations

from io import StringIO
import json
import os

from .. import api, learning
from ..cli_help import installed_version
from ..cli_views import impact_summary, present
from ..core.ops_daily import check_project
from ..guidance import normalize
from ..operations import engine
from ..operations.context import Project, destination
from ..operations.delivery import review_delivery
from ..operations.extensions import prepare_updates
from ..panel import collect_panel_data, panel_summary
from ..preflight import summary


def update_info(store, apply=False, *, preview=None, metrics=None):
    plan = prepare_updates(store, apply, preview=preview)
    inventory, updates, result = plan["inventory"], plan["updates"], plan["result"]
    if metrics is not None:
        metrics["preview"] = plan["preview"]
    lines = [f"Workbench {installed_version()} · {inventory['skills']} guías · catálogo validado",
             f"Guía integrada · SHA-256 {plan['bundle'][:12]}",
             "Solo copias gestionadas y extensiones locales. El programa no se reinstala."]
    lines.extend(f"{r['agent']} · {r['status']}" for r in result["results"])
    lines.extend(f"{name} → {item['version']} · {item['action']} · {item['task']}" for name, item in updates.items())
    if not result["ok"]:
        lines.append("Conflicto de guías. Revisa las copias locales antes de actualizar.")
    elif apply:
        lines.append("Sincronización terminada.")
    elif not updates and not any(r["status"] == "would_update" for r in result["results"]):
        lines.append("Sin actualizaciones locales pendientes.")
    return "\n".join(lines)


def assistant(task, version, mode="plan"):
    query = normalize(task)
    if mode == "search":
        return api.find_skill_for_task(task, version)
    if mode == "web" and "sitio web" not in query:
        task = "Sitio web " + task
    plan = json.loads(api.get_development_blueprint(task, version))
    if "error" in plan:
        raise ValueError(plan["error"])
    ux = plan["experience"]
    lines = [f"Objetivo · {task}", f"Punto de partida · {ux['menu']}", ux["layout"]]
    if "website" in ux:
        lines.extend([ux["website"]["theme"], ux["website"]["verify"]])
    elif any(word in query for word in ("error", "falla", "problema")):
        lines.append("Anota cómo reproducir el fallo y revisa el código con la opción 4.")
    else:
        lines.append("Comprueba si la configuración existente cubre el objetivo antes de crear un módulo.")
    challenge = plan["challenge"]
    lines.extend(["", "Antes de implementar", challenge["question"], challenge["alternative"],
                  "Caso a comprobar · " + challenge["counterexample"]])
    candidates = plan["reuse_review"]["candidates"]
    if candidates:
        lines.extend("Candidato para verificar · " + item["addon"] for item in candidates)
    else:
        lines.append("Sin coincidencias en el catálogo local. Verifica la configuración y los módulos instalados.")
    learned = learning.supplement(version)
    if learned:
        lines.extend(["", "Conocimiento local verificado", learned])
    lines.extend(["", "Guías relacionadas", *([i["path"] for i in plan["task_skills"][:4]] or plan["required_reading"]),
                  "Siguiente paso · valida con dos usuarios y comprueba si está listo para entregar."])
    return "\n".join(lines)


def _runtime_test_map(store, root, version):
    if store is None:
        return {}
    return store.get(f"lab-tests:{version}:{root}", {}) or {}


def _five_state_label(module_info, runtime_entry):
    if runtime_entry:
        status = runtime_entry.get("runtime_validation")
        if status == "passed":
            return f"Superadas en Odoo {runtime_entry.get('series', '')} ({runtime_entry.get('tests') or 0} pruebas)"
        if status == "failed":
            return "Ejecutadas con errores"
    discovery = module_info.get("discovery")
    if discovery == "absent":
        return "Ausentes"
    if discovery == "pending":
        return "Descubrimiento pendiente"
    return "Importación detectada · sin ejecutar"


def render_snapshot(data, key, metrics, *, technical=False, runtime_map=None):
    metrics.update({"riesgo estático": data["delivery"]["risk_label"],
                    "observaciones": data["security_and_style"]["total"],
                    "módulos con pruebas": data["tests_and_i18n"]["with_tests"]})
    if technical:
        return panel_summary(data)
    tests = data["tests_and_i18n"]
    if not tests["addon_count"]:
        return "No se encontraron módulos. Comprueba el proyecto con 10."
    if key == "4":
        issues = data["security_and_style"]["findings"]
        return "\n".join(i["message"] for i in issues[:5]) or "Sin avisos estáticos. Registra los pasos para reproducir el problema."
    if key == "6":
        rmap = runtime_map or {}
        has_runtime = any(rmap.get(m["name"], {}).get("runtime_validation") in ("passed", "failed") for m in tests["modules"])
        header = (
            "Estado de pruebas (con evidencia local de laboratorio Docker)."
            if has_runtime
            else ("Pruebas detectadas, sin ejecutar. Usa 24 para ejecutarlas en Odoo (Docker)."
                  if tests["with_tests"] else "Sin importaciones confirmadas. Pruebas sin ejecutar.")
        )
        return "\n".join([header, *(
            f"{m['name']} · {_five_state_label(m, rmap.get(m['name']))} · {m['test_methods']} métodos"
            for m in tests["modules"]
        )])
    note = "No hay evidencia suficiente para autorizar la entrega.\n" if key == "7" else ""
    return note + (f"Entrega pendiente · {tests['addon_count']} módulos\n"
            f"Observaciones: {data['security_and_style']['total']} · Importación detectada en módulos: {tests['with_tests']}\n"
            "Pide comparar los cambios y ejecutar las pruebas antes de entregar.")


def perform(key, project, store, level, value="", *, confirmed=False, metrics=None):
    metrics = metrics if metrics is not None else {}
    project = Project(*project)
    root, folder, version = project
    def show(name, data):
        return present(name, data, stream=StringIO())

    if key in ("1", "6") or (level == "1" and key in ("4", "7")):
        data = collect_panel_data(project.panel_target, version)
        text = render_snapshot(
            data, key, metrics,
            technical=key == "1" and level != "1",
            runtime_map=_runtime_test_map(store, root, version) if key == "6" else None,
        )
        if key == "1" and level != "1":
            text += "\n\nEntorno local\n" + engine.execute("monitor", root)
        return text
    if key == "2" and level != "1":
        dest = destination(folder, value)
        if not confirmed:
            raise PermissionError("Confirma la creación antes de escribir.")
        result = engine.execute("scaffold", dest, version)
        return f"Módulo creado · {dest}\n{len(result['files'])} archivos. No instalado en Odoo. Revisa con 4."
    if key == "16" and os.getenv("ODOO_WORKBENCH_ASSISTANT") == "ollama":
        from ..local_ai import ask_ollama
        response = ask_ollama(value, version=version)
        if response["ok"]:
            return "Ollama local · orientación sin ejecutar\n" + response["answer"]
        return "Modelo local no disponible. Plan sin conexión\n" + assistant(value, version)
    if key in ("2", "3", "8", "16"):
        return assistant(value, version, {"3": "web", "8": "search"}.get(key, "plan"))
    if key == "webcheck":
        audit = engine.read("website-audit", folder)
        return "\n".join([f"{audit['scanned_files']} archivos · {audit['errors']} errores · {audit['warnings']} avisos",
                          *(f"{i['path']}:{i['line']} · {i['message']}" for i in audit["findings"][:50]),
                          "Falta comprobar en navegador y móvil."])
    if key == "4":
        res = check_project(str(folder), version)
        metrics.update({"errores": res.data["errors"], "avisos": res.data["warnings"]})
        lines = [
            res.summary,
            f"Módulos: {res.data['addons']} · errores: {res.data['errors']} · avisos: {res.data['warnings']} (código + XML + seguridad + estilo)",
        ]
        for item in res.findings[:25]:
            loc = f"{item.file}:{item.line}" if item.line else item.file
            lines.append(f"  [{item.severity.upper()}] {loc} · {item.rule} · {item.message}")
        if res.not_run:
            lines.append("Sin ejecutar · " + ", ".join(res.not_run))
        return "\n".join(lines)
    if key == "5":
        result = engine.read("security", folder, version)
        metrics.update({"errores": result["errors"], "avisos": result["warnings"]})
        if level == "1":
            return (f"{result['files']} archivos · {len(result['findings'])} observaciones de permisos y seguridad.\n"
                    "Comprueba los permisos con dos usuarios diferentes.") if result["files"] else "Sin archivos revisables."
        return show("security", result)
    if key in ("7", "13"):
        result = review_delivery(project, store, value, impact_only=key == "13")
        metrics.update(result.metrics)
        if result.status == "missing_source":
            metrics["missing_source"] = True
            return (f"Entrega bloqueada · falta validar las fuentes de Odoo {version}.\n"
                    "Pulsa Ctrl+N (o escribe «n») para indicar la carpeta del código de Odoo y repetir el análisis. "
                    "No se completó el análisis.")
        if key == "13":
            return impact_summary(result.data)
        return "Entrega bloqueada\n" + summary(result.data)
    if key == "14":
        return show("graph", engine.read("graph", folder, version))
    if key == "15":
        return "\n".join(" · ".join(row) for row in store.history(root)) or "Sin revisiones guardadas."
    if key == "17":
        return engine.execute("monitor", root)
    if key == "18":
        result = engine.execute("incremental", folder, version, store)
        metrics.update({"revisados": len(result["checked"]), "errores": result["errors"], "avisos": result["warnings"]})
        return "\n".join([f"Revisados: {len(result['checked'])} · Reutilizados: {result['cached']}",
                          f"Retirados: {len(result['removed'])} · Errores: {result['errors']} · Avisos: {result['warnings']}",
                          *result["checked"], *result["details"], "Análisis parcial. No autoriza entregas."])
    if key == "19":
        return (learning.supplement(version) or "Sin comprobaciones locales verificadas para esta serie.") + "\n" + api.find_skill_for_task(value, version)
    if key == "20":
        return update_info(store, confirmed, preview=value, metrics=metrics)
    if key == "24":
        addon_path = folder / value if value else folder
        if not (addon_path / "__manifest__.py").is_file():
            raise ValueError("Indica el nombre de un módulo válido dentro de la carpeta del proyecto.")
        if not confirmed:
            raise PermissionError("Confirma la ejecución en Docker antes de arrancar contenedores.")
        result = engine.execute("test-run", addon_path, version, run=True)
        tests_count = next((s.get("tests") for s in reversed(result.get("results", [])) if s.get("tests") is not None), 0)
        metrics.update({"modulo": result["addon"], "runtime": result["runtime_validation"], "pruebas": tests_count})
        if store is not None:
            saved = _runtime_test_map(store, root, version)
            saved[result["addon"]] = {
                "series": result["series"],
                "runtime_validation": result["runtime_validation"],
                "tests": tests_count,
                "ok": bool(result.get("ok")),
            }
            store.put(f"lab-tests:{version}:{root}", saved)
        return show("test", result)
    if key == "25":
        if not confirmed:
            raise PermissionError("Confirma la exportación antes de crear el paquete de producción.")
        parts = (value or "docker").split("|")
        profile_name = parts[0] if parts and parts[0] in ("docker", "cloud", "bigdata") else "docker"
        cpus = float(parts[1]) if len(parts) > 1 and parts[1] else None
        ram_gb = float(parts[2]) if len(parts) > 2 and parts[2] else None
        pg_ram_gb = float(parts[3]) if len(parts) > 3 and parts[3] else None
        result = engine.execute(
            "release-export",
            root,
            version,
            profile=profile_name,
            cpus=cpus,
            ram_gb=ram_gb,
            pg_ram_gb=pg_ram_gb,
            save_config=True,
            force=True,
        )
        metrics.update({"perfil": profile_name, "modulos": result["addon_count"], "archivos": result["files_packaged"]})
        return show("stack", result)
    if key.startswith("ext:"):
        item = store.get("extensions", {})[key[4:]]
        return assistant(item["task"], version, item["action"])
    raise ValueError("Opción desconocida.")
