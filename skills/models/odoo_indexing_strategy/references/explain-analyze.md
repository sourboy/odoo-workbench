# EXPLAIN

Usar consulta real, parámetros representativos y presupuesto de coste. EXPLAIN
sin ANALYZE estima; ANALYZE ejecuta, incluso DML. Medir en copia adecuada; no
lanzar consultas pesadas en producción por defecto. Buffers hit no significa
coste cero; un seq scan puede ser óptimo para gran parte de la tabla.

Revisar estimadas vs reales, loops, filtro, I/O, sort spill y locks. Probar índice
candidato y comparar; no prometer que incluir state elimina todo filtro. CONCURRENTLY
reduce bloqueo normal de escrituras, no elimina todo bloqueo ni costes; puede dejar
índice inválido tras fallo. Planificar recuperación y revisar PostgreSQL exacto.
