"""A short design challenge and one observable TDD cycle, never test evidence."""
import re

from .guidance import normalize
from .workflows import FLOWS

# One decision per selected workflow. Resolve it from the project before asking.
DECISIONS = {
    "feature": (
        "¿Qué tarea del usuario sigue sin resolverse con la configuración o los módulos instalados?",
        "Probar la acción nativa y una vista heredada antes de crear un modelo o sobrescribir un método.",
        "Un segundo intento duplica el efecto o permite actuar sobre otra compañía.",
    ),
    "fix": (
        "¿Qué caso mínimo reproduce el fallo y qué caso parecido funciona?",
        "Comparar ambos con el mismo usuario y cambiar una sola condición antes de parchear.",
        "El error desaparece con privilegios de administrador y reaparece con el rol original.",
    ),
    "report": (
        "¿Con qué documento, moneda, fecha de corte y compañías se concilia el resultado?",
        "Probar filtros y agrupación nativa antes de escribir SQL o crear otra fuente de datos.",
        "Una reversión o un cambio de compañía altera el total o expone filas sin permisos.",
    ),
    "bigdata": (
        "¿Cuántas filas toca cada operación y qué memoria, latencia y frescura admite el proyecto?",
        "Medir una consulta selectiva o un lote acotado antes de persistir otro cálculo.",
        "La segunda ejecución duplica filas o el pico de memoria crece con el histórico completo.",
    ),
    "migration": (
        "¿Qué contratos y saldos deben coincidir entre origen y destino?",
        "Comparar las dos fuentes y usar la migración nativa donde cubra el contrato.",
        "Repetir la migración pierde relaciones o duplica asientos o adjuntos.",
    ),
    "release": (
        "¿Qué evidencia pertenece exactamente al candidato y qué restauración se ensayó?",
        "Mantener el artefacto anterior hasta demostrar en una copia que el candidato es recuperable.",
        "La auditoría pasó para otro artefacto o la restauración dejó adjuntos inaccesibles.",
    ),
}


def deliberation(task, workflow, operation="read", record_count=0):
    """Use the chosen workflow and the normalized workload from the blueprint."""
    if workflow not in FLOWS:
        raise ValueError(f"Flujos disponibles: {', '.join(FLOWS)}")
    question, alternative, counterexample = DECISIONS[workflow]
    if workflow == "release":
        return dict(question=question, alternative=alternative, counterexample=counterexample,
                    red="En CI de prueba, retirar una evidencia y verificar que se bloquea la entrega.",
                    green="Verificar el paquete íntegro y sus evidencias en el pipeline protegido.",
                    refactor="Conservar el control negativo y el procedimiento de recuperación. No desplegar desde el plan.")

    q = normalize(task)
    report = (workflow == "report" or operation in {"report", "export"}
              or bool(re.search(r"\b(informe\w*|report\w*|export\w*|xlsx|pdf|qweb)\b", q)))
    bulk = (workflow == "bigdata" or record_count > 0 or operation in {"import", "batch", "aggregate"}
            or bool(re.search(r"\b(oom|millones|masiv\w*|clickhouse|big ?data|recomput\w*)\b", q)))
    ux = re.search(r"\b(ux|interfaz|pantalla|formulario|vista\w*|menu\w*|widget\w*|owl|kanban)\b", q)
    red = "Probar la regla de negocio desde la acción pública con el rol real y observar el fallo previsto."
    if report:
        red = "Fijar filtros, totales y permisos en una prueba que detecte la diferencia antes del cambio."
    elif ux:
        red = "Reproducir desde el menú con un rol real y comprobar en qué paso falla guardar o reabrir."
    elif workflow == "migration":
        red = "Capturar un caso de origen y demostrar la diferencia al migrar una copia sin la corrección."
    elif workflow == "fix":
        red = "Aislar el fallo en una prueba de regresión y confirmar la primera causa con un caso de control."
    elif bulk:
        red = "Reproducir el exceso de recursos o el resultado incorrecto con un conjunto acotado y medible."
    green = ("Ensayar la migración mínima en una copia y conciliar datos y relaciones."
             if workflow == "migration" else "Aplicar el cambio mínimo y repetir la prueba con los mismos permisos.")
    if bulk:
        green += " Medir filas tocadas, consultas, memoria pico y duración."
    if ux:
        green += " Guardar y reabrir en pantalla estrecha."
    return dict(question=question, alternative=alternative, counterexample=counterexample, red=red, green=green,
                refactor="Eliminar duplicación sin cambiar el contrato. Repetir la prueba y revisar consumidores afectados.")
