"""Select curated probes and optional independently verified, local facts."""
import re

from .guidance import normalize

VOLUME = ("business/odoo_bigdata_patterns", "casos-volumen.md")
ANALYTICS = ("business/odoo_analytics_pipeline", "casos-clickhouse.md")
UX = ("views/odoo_user_experience", "importes-grandes.md")
DEBUG = "devops/odoo_debugging"

# Require both a specific context and a symptom. Never infer a series from
# the user's target version when the integration contract is unversioned.
DIAGNOSTICS = (
    (18, "lotes-y-conciliacion.md", (
        ("reconcile-latency", r"conciliaci|conciliar|reconcil", r"lent[oa]|latencia|tarda|slow|timeout",
         "Medir por separado la pantalla, las RPC y el total SQL con el mismo usuario. Un índice puede acelerar una consulta y dejar intacta la demora visible."),
        ("batch-finish", r"paralel|concurren|workers|simultane", r"pendiente|no (?:termina|finaliza|avanza)|atascad|stuck|doble cierre",
         "Sincronizar dos transacciones al completar los últimos bloques. Verificar un solo cierre y repetir la notificación sin duplicar efectos."),
    )),
    (19, "diagnostico-19.md", (
        ("optional-pdf", r"\bpdf\b|certificado", r"revierte|rollback|impide (?:completar|finalizar)|bloquea (?:el cierre|la operacion)",
         "Simular el fallo del documento y comprobar qué debe persistir. Acordar si es obligatorio antes de separar su generación."),
        ("asset-units", r"scss|sass|assets", r"\b(?:min|max)\s*\(|incompatible units|unidades incompatibles",
         "Compilar una regla mínima con las unidades originales en el bundle real, con y sin depuración de recursos."),
        ("employee-access", r"hr[._](?:employee|version)|\bemplead[oa]s?\b", r"accesserror|acceso denegado|sin permiso|access denied",
         "Repetir la lectura vía HTTP con el usuario afectado. Revisar campos delegados, grupos, compañías y reglas. Probar también una lectura que deba denegarse."),
        ("menu-query", r"\bmenus?\b|navbar", r"(?:dos|ambos|varios) (?:menus? )?activos|doble seleccion|both active",
         "Comparar la ruta sola y con cada combinación de parámetros. Verificar qué único elemento debe quedar seleccionado."),
        ("xml-comment", r"xml", r"comentario|within comment|double hyphen",
         "Aislar el comentario y validar el XML. Buscar dos guiones consecutivos dentro del comentario antes de investigar la herencia de la vista."),
        ("anonymous-route", r"""\bauth\s*=\s*['"]?none\b""", r"request\.env|usuario|anonim|nonetype|uid|usererror",
         "Reproducir sin sesión y sin base seleccionada cuando corresponda. Verificar si existe usuario antes de acceder al entorno y conservar las restricciones de la ruta."),
        ("field-language", r"campo|etiqueta|field|label", r"idioma|traducci|translation|locale",
         "Comparar el nombre técnico y la vista efectiva con el mismo rol en dos idiomas antes de volver a crear el campo."),
        ("demo-fixtures", r"\bdemo\b|with-demo", r"no (?:carga|aparece|existe|encuentra)|falta|missing|login|303",
         "Confirmar base, puerto, redirección y datos de prueba. En una base nueva de 19 comprobar --with-demo o crear datos explícitos."),
        ("session-load", r"session_info|inicio de sesion|carga inicial", r"lent[oa]|latencia|tarda|agregad|slow|timeout",
         "Medir consultas, tiempo y bytes de session_info con y sin estadísticas. Probar carga bajo demanda con el mismo usuario y compañías."),
        ("unlink-compute", r"computad|compute|calculad|recalcul|recomput", r"unlink|set[ _]null|al (?:borrar|eliminar)|tras (?:borrar|eliminar)",
         "Comparar desvincular con borrar mediante ORM. Revisar @api.depends y releer el valor almacenado en otra transacción antes de modificar unlink()."),
        ("boolean-setting", r"config_parameter|set_param|ajustes|res\.config\.settings", r"boolean|vuelve a true|no guarda false|reactiva|se activa solo",
         "Probar clave ausente, verdadero y falso. Inspeccionar el valor persistido y reabrir ajustes. Distinguir False de la cadena 'False'."),
        ("attachment-size", r"file_size|ir\.attachment|adjunt|attachment", r"out of range|int4|overflow|desbord|(?:gb|gib)\b|demasiado grande",
         "Verificar el tipo de columna y simular tamaños de 2³¹−1 y 2³¹ bytes como metadatos, sin subir archivos ni truncar el tamaño."),
        ("staging-storage", r"staging|neutraliz|copia de pruebas", r"bucket|almacenamiento externo|\bs3\b|storage",
         "Bloquear salidas y usar un proveedor simulado. Comprobar destino y permisos efectivos del proceso, incluidas identidades heredadas."),
    )),
    (None, "lotes-y-conciliacion.md", (
        ("export-ack", r"\b(?:export|import(?!e)|sincroniz|integracion)", r"\b(?:http|status|codigo)\s*200\b|2xx|rechazo parcial",
         "Simular una respuesta HTTP 200 con rechazos. Conciliar los identificadores enviados y aceptados antes de marcar el lote como completo."),
        ("export-progress", r"\b(?:export|import(?!e)|sincroniz)", r"supera (?:el )?100\s*%|mas (?:del? )?100\s*%|progreso incorrecto|over 100\s*%",
         "Añadir filas durante una exportación ficticia. Fijar la población por bloque y comprobar el progreso, las omisiones y los duplicados."),
    )),
)


def case_checks(task, profile):
    """Offer bounded diagnostic probes. A matching series does not prove a cause."""
    q = normalize(task)
    matches = []
    target = (profile or {}).get("major")

    def add(key, location, probe, major=18):
        skill, reference = location
        matches.append({"id": key, "skill": skill, "reference": reference,
                        "origin_series": f"{major}.0" if major else None,
                        "different_series": major is None or target != major,
                        "probe": probe})

    if re.search(r"made_sequence_gap|secuencias? dispersas?|huecos? de secuencia|secuencias? salteadas?", q) or (
            re.search(r"memoria|memoryerror|\boom\b", q) and re.search(r"contabiliz|secuencia|publicar facturas", q)):
        add("sparse-sequences", VOLUME,
            "Comparar dos números consecutivos y dos muy separados por diario y prefijo. Medir filas cargadas y comprobar huecos reales sin desactivar el cálculo.")
    if re.search(r"\b(clickhouse|peerdb|replacingmergetree)\b", q):
        start = len(matches)
        if re.search(r"\b62\b|pagin|offset|union all|alias|columnas?", q):
            add("ch-pagination", ANALYTICS,
                "Comprobar orden global único, LIMIT antes de OFFSET y nombres de columnas. Concatenar páginas y cotejar con el resultado completo al mismo corte.")
        if re.search(r"peerdb|\bfinal\b|borrad|eliminad|tombstone|duplicad|\bcdc\b|replacingmergetree", q):
            add("ch-tombstones", ANALYTICS,
                "Ensayar alta, corrección tardía, repetición y baja lógica por clave y compañía. Seleccionar la versión vigente antes de excluir bajas.")
        if re.search(r"fallback|desconexion|conexion|timeout|caida|agot[ao]|memoria|\boom\b|\btls\b|\bdns\b", q):
            add("ch-fallback", ANALYTICS,
                "Distinguir desconexión de agotamiento de recursos. Probar el respaldo con límites y permisos, e indicar la fuente efectiva o el fallo.")
        if len(matches) == start:
            add("ch-cut", ANALYTICS,
                "Alinear instantánea, corte fiscal, moneda y compañías autorizadas antes de comparar saldos. Medir el rezago y detectar exportaciones incompletas.")
    if re.search(r"\b(iva|impuesto\w*|base imponible)\b", q) and re.search(r"exent|nulo|\bnull\b|gravada|consolidado", q):
        add("tax-null", VOLUME,
            "Comparar la misma operación con clasificación verdadera, falsa y desconocida. Conciliar base, impuesto y retenciones por separado.")
    if re.search(r"reintento|retry", q) and re.search(r"cola|indice|pospuest|cron|lento", q):
        add("retry-index", VOLUME,
            "Comparar IDs elegibles con fecha nula, vencida y futura antes de comparar planes y filas descartadas por el filtro.")
    if re.search(r"importe|monto|monetary", q) and re.search(r"estrech|movil|desbord|pantalla|qweb", q):
        add("large-amounts", UX,
            "Probar importe largo, negativo y cero en pantalla estrecha. Verificar signo, moneda y decimales en la tarjeta y el detalle.")
    for major, reference, rules in DIAGNOSTICS:
        for key, context, signal, probe in rules:
            if re.search(context, q) and re.search(signal, q):
                add(key, (DEBUG, reference), probe, major)
    selected = matches[:3]
    if selected and target:
        from .learning import current
        verified = current(target, {item["id"] for item in selected})
        for item in selected:
            if item["id"] in verified:
                item["local_check"] = verified[item["id"]]
    return selected
