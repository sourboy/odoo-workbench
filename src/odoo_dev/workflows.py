"""User-selectable development workflows. The release policy is independent of preferences."""
import json
from pathlib import Path
import re

from .guidance import normalize
from .inventory import read_source

STEPS = {
    "inspect": "Confirmar versión, alcance y dependencias",
    "reuse": "Evaluar funciones nativas, OCA y módulos instalados",
    "reproduce": "Reproducir el fallo con una prueba que falle",
    "sources": "Comprobar métodos y campos contra la fuente local",
    "compare": "Contrastar origen y destino y ensayar la migración",
    "measure": "Medir volumen afectado, memoria, tiempos y bloqueos",
    "design": "Definir contratos, permisos y criterios de aceptación",
    "implement": "Implementar el cambio mínimo y sus pruebas",
    "render": "Renderizar el reporte y conciliar importes y permisos",
    "recovery": "Ensayar restauración de base y filestore",
    "risk": "Revisar efectos en datos, archivos y rendimiento",
    "impact": "Verificar módulos consumidores y reportes",
    "test": "Probar instalación, actualización y regresión",
    "security": "Auditar el artefacto y el entorno de entrega",
    "gate": "Verificar evidencia antes de entregar",
}
FLOWS = {
    "feature": ("Módulo nuevo o extensión", "reuse sources design implement"),
    "fix": ("Corrección con prueba de regresión", "reproduce sources implement"),
    "report": ("Reporte o exportación", "reuse sources design implement render"),
    "bigdata": ("Alto volumen o cálculo masivo", "sources measure design recovery implement"),
    "migration": ("Migración entre versiones", "sources compare measure recovery implement"),
    "release": ("Revisión antes de desplegar", "sources recovery"),
}
TAIL = ["risk", "impact", "test", "security", "gate"]


def recommend(task, count=0):
    if count < 0:
        raise ValueError("El volumen debe ser positivo o cero si se desconoce.")
    q = normalize(task)
    rules = [
        ("migration", r"migr\w*|portar|upgrade|cambio de version", "La tarea requiere comparar dos series."),
        ("bigdata", r"big ?data|clickhouse|millones|masiv\w*|recomput\w*|oom|memoryerror|secuencias? dispersas?|peerdb|store\s*=\s*true",
         "Existe riesgo de amplificar el trabajo o agotar memoria."),
        ("fix", r"bug|error|fall\w*|corregir|regresion|traceback|corrup\w*", "Conviene empezar reproduciendo el fallo."),
        ("report", r"report\w*|informe|xlsx|pdf|qweb|export\w*", "Hay que validar el resultado y su alcance."),
        ("release", r"desplegar|despliegue|release|deploy|produccion", "La prioridad es comprobar la entrega."),
    ]
    for name, pattern, reason in rules:
        if re.search(r"\b(?:" + pattern + r")\b", q):
            return name, reason
        if name == "bigdata" and count and re.search(r"calculad|computad|agregaci|recalcul", q):
            return name, "Se declaró volumen para un cálculo. Medir las filas realmente afectadas."
    return "feature", "Empezar por reutilización y diseño cuando no hay una tarea más específica."


def workflow(task="", choice="", steps="", count=0, config=None):
    if config:
        data = config if isinstance(config, dict) else json.loads(read_source(Path(config)))
        if (not isinstance(data, dict) or set(data) != {"workflow", "steps"}
                or not isinstance(data["workflow"], str) or not isinstance(data["steps"], list)
                or not all(isinstance(s, str) for s in data["steps"])):
            raise ValueError("Configuración inválida. Generarla con workflow --save.")
        if not choice and not steps:
            choice, steps = data["workflow"], ",".join(data["steps"])
    suggested, reason = recommend(task, count)
    chosen = choice or suggested
    if chosen not in FLOWS:
        raise ValueError(f"Flujos disponibles: {', '.join(FLOWS)}")
    order = [s.strip() for s in steps.split(",")] if steps else ["inspect", *FLOWS[chosen][1].split(), *TAIL]
    if not steps and not choice and chosen == "bigdata" and re.search(
            r"\b(error|fall\w*|oom|memoryerror|regresion|desconexion|timeout)\b", normalize(task)):
        order.insert(order.index("sources"), "reproduce")
    if not steps and not choice and chosen in {"bigdata", "migration", "fix"}:
        if re.search(r"\b(report\w*|informe|xlsx|pdf|qweb|export\w*)\b", normalize(task)):
            order.insert(order.index("risk"), "render")
    if set(order) - STEPS.keys() or len(set(order)) != len(order):
        raise ValueError(f"Indica pasos distintos entre {', '.join(STEPS)}")
    return {"recommended": suggested, "reason": reason, "workflow": chosen, "steps": order,
            "options": {k: v[0] for k, v in FLOWS.items()}, "available_steps": STEPS,
            "policy": "El orden es personalizable. Los requisitos de entrega se calculan aparte."}


def show_workflow(result):
    rows = ["Flujos de Odoo Dev"]
    for name, title in result["options"].items():
        tag = " (recomendado)" if name == result["recommended"] else ""
        rows.append(f"  {name} · {title}{tag}")
    rows.extend([result["reason"], f"Flujo elegido · {result['workflow']}"])
    rows.extend(f"  {i}. {s} · {STEPS[s]}" for i, s in enumerate(result["steps"], 1))
    rows.extend(["Elige con --choose o personaliza con --steps paso1,paso2 y --save RUTA.",
                 "Pasos disponibles · " + ", ".join(STEPS), result["policy"]])
    return "\n".join(rows)
