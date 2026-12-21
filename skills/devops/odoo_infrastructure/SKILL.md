---
name: odoo-infrastructure
description: Despliegue y seguridad de Odoo en Docker y Linux, auditoría, dimensionamiento de PostgreSQL, pools, memoria y workers.
---

# Infraestructura para big data

Comprobar serie Odoo, PostgreSQL/Python compatibles, recursos/cgroups efectivos,
procesos HTTP/cron/jobs, conexiones por proceso, memoria pico y carga analítica.
No repartir toda RAM entre workers: reservar SO, PostgreSQL, caché y otros servicios.
CPU×2+1 es una heurística, no dimensionamiento garantizado.

work_mem se consume por operación y puede multiplicarse por paralelismo/conexiones;
effective_cache_size es estimación del planner, no reserva. No imponer topes de
shared_buffers o mínimo wal_buffers universales. Ajustar con estadísticas y plan
real. Autovacuum/retención de WAL/slots son parte del presupuesto de almacenamiento.
No borrar índices solo porque idx_scan=0: considerar periodo/reset y constraints.

No proponer PgBouncer transaction pooling sin verificar características de sesión,
LISTEN/NOTIFY, cursores y runner instalados. 15 usa ruta longpolling; series posteriores
usan websocket según stack; tomar config proxy de la documentación exacta. proxy_mode
solo detrás de proxy de confianza. dbfilter no configura CDN ni TLS por sí mismo.

Backups incluyen DB y filestore coherentes, addons y configuración; ensayar restore.
Blue/green no garantiza zero downtime si esquema o assets son incompatibles. Medir
p95, locks, conexiones, RAM, lag y colas con umbrales acordados. No instalar ni cambiar
configuración productiva como efecto de una consulta de diagnóstico.


Identificar primero el stack que usa el equipo y conservarlo si cubre sus
necesidades. Para un despliegue Docker sencillo sin plataforma establecida,
usar Compose directo. Tratar Coolify y otros gestores como integraciones
opcionales que ejecutan el mismo flujo de entrega.

Exigir la [auditoría previa al despliegue](../../core/odoo_linting_cicd/references/security-gates.md)
en el pipeline existente. Mantener **BLOQUEADO** hasta acreditar los controles
del entorno y del artefacto. Una prueba local de arranque no cubre ese requisito.

Para preparar o revisar una configuración concreta:

- [Despliegue Docker para desarrollo, staging y producción](references/docker-deployment.md).
  Incluye Compose local y un recorrido de pruebas con base aislada.
- [Seguridad operativa de Linux, Docker y Odoo](references/deployment-security.md).
  Revisar acceso al host, puertos, runtime, secretos y recuperación.
- [Calcular una configuración inicial](references/sizing-calculator.md).
  Usar `get_infrastructure_baseline` con CPU y RAM efectivas y mediciones de carga.
- [Perfiles PostgreSQL 17 por entorno](references/postgresql-profiles.md).
  Ejemplos ficticios para calcular presupuestos y contrastarlos con mediciones.
- [Dimensionamiento conjunto de PostgreSQL y Odoo](references/postgresql-odoo-sizing.md).
  Escenarios de host compartido, PostgreSQL dedicado y ClickHouse.
- [Verificar configuración y diagnosticar memoria](references/postgresql-verification.md).
  Consultas de solo lectura y señales por capa.
