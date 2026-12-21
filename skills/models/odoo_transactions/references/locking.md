# Bloqueos

Elegir bloqueo por recurso real y duración de transacción. Orden estable reduce
riesgo de deadlocks, no lo elimina. No usar hash(str) de Python: varía entre procesos.

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Contexto privado autorizado; namespace/resource_id enteros int32 estables y acordados entre todos los workers."} -->
```python
self.env.cr.execute("SELECT pg_try_advisory_xact_lock(%s, %s)", (namespace, resource_id))
acquired = self.env.cr.fetchone()[0]
```

cr.execute no devuelve cursor. Si no se adquiere el lock, omitir/reprogramar según
contrato. No devolver éxito al capturar fallos de procesamiento. Locks advisory
son cooperativos y visibles en pg_locks. Los xact locks se liberan al terminar
transacción; no protegen después de un commit. SELECT FOR UPDATE no aplica ACL;
validar autorización y diseño de caché/flush antes de SQL. SKIP LOCKED sirve para
colas diseñadas para ello, no para omitir arbitrariamente registros de un reporte.
