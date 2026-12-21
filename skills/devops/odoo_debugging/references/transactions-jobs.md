# Transacciones, caché y jobs

| Observación | Siguiente comprobación |
| --- | --- |
| 25P02 | Buscar el error anterior de la misma transacción. Un cursor abortado no admite más trabajo normal. |
| 23505 | Identificar la constraint y la clave de negocio. Distinguir duplicado válido para deduplicar de violación que debe propagarse. |
| 40001 o 40P01 | Localizar transacciones y orden de acceso. Revisar qué excepciones reintenta el entrypoint instalado y si repetir la unidad puede duplicar efectos externos. |
| Relectura sin cambios tras otra escritura | Confirmar que la otra transacción hizo commit. Comparar flush/caché con un observador en transacción nueva. Invalidar un recordset no cambia el snapshot. |
| Espera de lock | Muestrear estado, `wait_event_type`, `wait_event`, edad de transacción y bloqueadores con `pg_stat_activity` y `pg_blocking_pids`, con el rol de diagnóstico autorizado. Comparar con el orden real de operaciones. |

Consultar la [guía de caché ORM](../../../models/odoo_transactions/references/cache-invalidation.md)
para las firmas de flush e invalidación por serie. Capturar un error esperado fuera del savepoint de Odoo que protege
esa operación. Dejar fallar la unidad si compromete sus invariantes. Los reintentos
de un request, cron y cola tienen fronteras distintas. Si el runner reintenta,
la unidad debe poder ejecutarse de nuevo con seguridad.

## OCA queue_job

En la revisión de 18.0 consultada, el job recibe solo claves de contexto
permitidas por `_job_prepare_context_before_enqueue_keys`. Revisar el job con
el usuario, compañías y contexto efectivos. No inferir el contexto solo del
botón que encoló. Si el job queda en espera, comprobar estado, ETA, canal,
capacidad, runner, workers y logs antes de crear otro.

Separar tres comprobaciones:

1. **Encolado.** En la rama 18.0 revisada, `odoo.addons.queue_job.tests.common.trap_jobs`
   permite verificar número de trabajos, método, argumentos y propiedades.
2. **Resultado del método.** Ejecutarlo directamente con fixtures para comportamiento,
   permisos e idempotencia. El bypass de cola cambia el entorno transaccional.
3. **Integración del runner.** Usar base aislada, fixtures ya visibles para otra
   conexión, observador con plazo y limpieza. Verificar reintentos, expiración
   o fallo permanente y efectos. Los fixtures de `TransactionCase` sujetos a
   rollback no se publican a un worker separado.

La identidad de cola reduce encolados duplicados según el runner; la identidad
de negocio controla efectos repetidos. Un commit local y un efecto remoto son
eventos distintos. Para cron, verificar la API de progreso y frontera de
transacción de la rama exacta antes de trasladar lógica de queue_job.

- [OCA queue_job, pruebas 18.0](https://github.com/OCA/queue/blob/45bc009c6c213507a25d2ad0a26955ebd774bd43/queue_job/tests/common.py)
- [OCA queue_job, contexto 18.0](https://github.com/OCA/queue/blob/45bc009c6c213507a25d2ad0a26955ebd774bd43/queue_job/models/base.py)
- [OCA queue_job, configuración 18.0](https://github.com/OCA/queue/blob/18.0/queue_job/readme/CONFIGURE.md)
- [PostgreSQL 17, estadísticas de actividad](https://www.postgresql.org/docs/17/monitoring-stats.html)
- [PostgreSQL 17, funciones de información](https://www.postgresql.org/docs/17/functions-info.html)
- [PostgreSQL 17, SQLSTATE](https://www.postgresql.org/docs/17/errcodes-appendix.html)
