"""Evidence for each stage, independent of authorization to release."""
import re

from .guidance import normalize
from .workflows import FLOWS, STEPS

# Exit condition and evidence for each selectable step.
CRITERIA = {
    "inspect": ("Identificar al operador, el resultado esperado, el alcance y lo excluido.", "Escenario observable, serie y dependencias."),
    "reuse": ("Comparar configuración, Odoo nativo y OCA antes de ampliar.", "Alternativas y motivo de la elección."),
    "sources": ("Confirmar la firma, campos y permisos en la rama instalada.", "Ruta y revisión de la fuente, dudas abiertas."),
    "design": ("Definir el contrato, acceso, flujo de usuario y alternativa sin sobrescribir.", "Criterios de aceptación y decisión de arquitectura."),
    "reproduce": ("Reproducir el fallo y un control sano con el mismo usuario.", "Prueba que distingue la causa de una coincidencia."),
    "compare": ("Contrastar esquemas y API de ambas series. Ensayar dos veces la transformación.", "Diferencias y conciliación antes y después."),
    "measure": ("Comparar filas leídas y afectadas, consultas, memoria, p95 y bloqueos al mismo corte.", "Volumen, entorno, repeticiones y presupuesto acordado."),
    "recovery": ("Restaurar base y filestore sincronizados en una copia.", "Lectura de una muestra verificada tras restaurar y tiempo empleado."),
    "implement": ("Primero una prueba que falle, luego el cambio mínimo que la haga pasar y después refactorizar.", "Fallo, resultado correcto y control sano por incremento."),
    "render": ("Generar el reporte con los filtros y el rol reales en la copia.", "Totales conciliados, moneda, zona horaria y denegación comprobadas."),
    "risk": ("Revisar impacto en registros, archivos, permisos y tiempo de operación.", "Riesgos, mitigaciones y condición de reversión."),
    "impact": ("Identificar consumidores directos e indirectos del cambio.", "Contratos, módulos, reportes y pruebas correspondientes."),
    "test": ("Separar instalación limpia, actualización y regresiones.", "Pruebas ejecutadas, fallidas, omitidas y bloqueadas."),
    "security": ("Comprobar permisos mínimos, denegaciones y aislamiento por compañía.", "Auditoría del candidato, sus dependencias y el entorno."),
    "gate": ("Contrastar evidencia firmada con el artefacto exacto.", "Controles pendientes y decisión del proceso protegido."),
}


STAGE_SKILLS = {
    "inspect": "core/odoo", "reuse": "core/odoo_native_extension",
    "design": "core/odoo_architecture", "sources": "core/odoo_version_knowledge",
    "reproduce": "devops/odoo_debugging", "compare": "devops/odoo_migrations",
    "measure": "business/odoo_bigdata_patterns", "recovery": "devops/odoo_migrations",
    "implement": "core/odoo_core_development", "render": "views/odoo_reports",
    "risk": "core/odoo_review_audit", "impact": "business/odoo_module_interaction",
    "test": "devops/odoo_testing_core", "security": "business/odoo_security_introduction",
    "gate": "core/odoo_linting_cicd",
}


def engineering_plan(task, version, flow, count=0):
    if count < 0 or flow["workflow"] not in FLOWS:
        raise ValueError("Volumen o flujo inválido.")
    q = normalize(task)
    steps = flow["steps"]
    required = ["inspect", "sources", "risk", "impact", "test", "security", "gate"]
    if flow["workflow"] == "migration" or re.search(r"migracion de version|migracion entre|upgrade", q):
        required.extend(["compare", "recovery"])
    if flow["workflow"] == "report" or re.search(r"report|informe|pdf|xlsx|qweb", q):
        required.append("render")
    if count or flow["workflow"] == "bigdata":
        required.append("measure")
    storage = bool(re.search(r"\bs3\b|adjunto|attachment|storage|filestore", q))
    if storage:
        required.append("recovery")

    stages = []
    for i, step in enumerate(steps):
        acceptance, evidence = CRITERIA[step]
        skill = STAGE_SKILLS[step]
        if step == "design" and re.search(r"vista|menu|formulario|kanban|widget|\bux\b", q):
            skill = "views/odoo_user_experience"
            acceptance += " Validar el recorrido desde el menú con el rol real, teclado y pantalla estrecha."
        if step == "implement" and re.search(r"\bowl\b|componente web", q):
            skill = "views/odoo_owl_frontend"
        if step == "render" and "xlsx" in q:
            skill = "views/odoo_xlsx_reports"
        if step == "measure" and "clickhouse" in q:
            skill = "business/odoo_analytics_pipeline"
            acceptance += " Conciliar cortes, eventos tardíos y bajas por compañía y moneda."
        if storage and step == "risk":
            acceptance += " Verificar el vínculo persistido y la huella antes de liberar la copia local."
        if storage and step == "test":
            acceptance += " Simular caída de almacenamiento, reintento, cambio concurrente y lectura en otra transacción."
        if step == "measure" and count:
            evidence += f" Volumen declarado de {count} registros."
        stages.append({"etapa": step, "skill": skill, "accion": STEPS[step], "depende_de": steps[i-1:i] if i else [],
                       "aceptacion": acceptance, "evidencia": evidence, "estado": "pendiente"})
    return {"flujo": flow["workflow"], "conteo": count, "etapas": stages,
            "pendiente": [key for key in dict.fromkeys(required) if key not in steps],
            "politica": f"Odoo {version or 'por confirmar'}. Este plan no autoriza producción."}
