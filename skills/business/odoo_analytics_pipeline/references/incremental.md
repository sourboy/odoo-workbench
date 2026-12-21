# Extracción incremental y recuperación

1. Para un snapshot inicial consistente definir corte y estrategia de cambios
   concurrentes; paginar por clave estable, no OFFSET en datos mutables.
2. En polling usar watermark compuesto `(write_date, id)` y límite superior por
   ejecución; deduplicar por ID origen y versión. La precisión temporal, commits
   tardíos y escrituras SQL sin write_date impiden prometer captura perfecta.
3. Usar ventana de solapamiento y conciliaciones periódicas. Capturar borrados
   con tombstones/auditoría o CDC; write_date por sí solo no detecta eliminaciones.
4. CDC necesita snapshot + posición de log coordinados, esquema evolutivo,
   monitorización del replication slot y política de retención. Validar con DBA.
5. Persistir checkpoint solo tras confirmar destino. Si falla entre escribir
   destino y checkpoint, reintentar un upsert idempotente; no prometer exactly-once.
6. Cambios tardíos reabren particiones/resúmenes afectados. Probar abonos, cambios
   de moneda, cancelaciones, borrados y modificación de dimensiones.

Pruebas: reinicio a mitad de lote, entrega duplicada, mismo timestamp en muchos
registros, caída del destino, evolución de esquema y conciliación por compañía/periodo.
Este es un contrato de diseño; elegir con evidencia un conector y versión concreta.
