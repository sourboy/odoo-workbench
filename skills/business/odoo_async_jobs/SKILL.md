---
name: odoo-async-jobs
description: Procesar importaciones, operaciones y reportes largos con jobs o cron, con idempotencia, permisos y límites transaccionales explícitos.
---
# Jobs y cron

Elegir ejecución asíncrona cuando el tiempo medido o memoria excede el presupuesto
interactivo, o cuando hace falta reintento durable. No imponer límites universales
de filas/segundos. Confirmar OCA queue_job y configuración del runner en la rama
instalada; no asumir un comando `odoo-bin queuejob` universal.

## Contrato del trabajo

- Método sobre modelo persistente; el wizard solo recoge parámetros y crea solicitud.
- Guardar solicitante, compañías autorizadas, parámetros, estado, checkpoint y
  resultado. Revalidar permisos al ejecutar y al descargar; no sudo por comodidad.
- Una transacción acotada por job. No commits manuales: framework confirma/revierte.
- Idempotencia mediante clave única y verificación de estado; identity_key de una
  cola evita ciertos duplicados pendientes, no sustituye idempotencia de negocio.
- Efectos externos requieren clave idempotente del proveedor u outbox y conciliación.
- Reintentar errores transitorios con límite; errores funcionales visibles, no loops.
- Mantener acciones de negocio existentes; no escribir state para simularlas.

## Cron

Procesar un lote acotado por invocación, con estado durable y comportamiento seguro
ante concurrencia. El scheduler coordina ejecuciones; verificar bloqueo según
recurso compartido, no afirmar que dos threads ejecutan siempre el mismo cron.
Un advisory lock transaccional se libera al commit: no protege trabajo posterior.
Para APIs de progreso/batching usar exactamente las disponibles en la serie.

`numbercall` y `doall` existen en 17.0 y se eliminan en 18.0. En 15–17 configurar
numbercall=-1 cuando se desea repetición indefinida. No copiar XML de otra serie.

## Reportes asíncronos

Solicitud persistente con criterios y alcance; job genera archivo y adjunta al
modelo de solicitud. No conservar estado solo en TransientModel, que se limpia.
Controlar acceso al attachment y su retención. Avisar cuando esté listo, mostrar
fecha de corte y errores. Segmentar exportaciones para respetar memoria.

## Validación

Repetir job, reiniciar a mitad de lote, ejecutar concurrentemente, revocar permisos
antes de ejecutar, borrar origen y simular timeout del destino. Comprobar que no
se duplican facturas, eventos o archivos y que otro usuario no puede descargarlos.

## Fuentes

- [OCA queue_job 18](https://github.com/OCA/queue/tree/18.0/queue_job)
- [Cron 17](https://github.com/odoo/odoo/blob/17.0/odoo/addons/base/models/ir_cron.py)
- [Cron 18](https://github.com/odoo/odoo/blob/18.0/odoo/addons/base/models/ir_cron.py)

Ver business/odoo_bigdata_patterns para lotes y business/odoo_analytics_pipeline
para sincronización incremental.
