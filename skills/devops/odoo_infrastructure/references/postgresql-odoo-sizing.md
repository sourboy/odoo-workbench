# Dimensionar PostgreSQL y Odoo juntos

Primero registrar versiones y topología, RAM/CPU efectiva de cada cgroup,
almacenamiento y latencia de I/O, bases atendidas, concurrencia por tipo de
operación y objetivo de recuperación. Cada despliegue necesita su propio
presupuesto y las mediciones que lo sostienen.

| Escenario | Decisión inicial |
| --- | --- |
| Odoo y PostgreSQL en el mismo host | Reservar memoria para sistema, caché y otros servicios. Presupuestar ambos contenedores bajo el límite efectivo del host. Probar el pico de cron y reportes cuando coinciden con tráfico HTTP. |
| PostgreSQL dedicado | Dimensionar con transacciones, sesiones activas y mantenimiento del servidor. Separar desarrollo, staging y producción cuando compitan por recursos o deban tener distinto ciclo de vida. |
| Odoo transaccional más ClickHouse | Mantener margen para escrituras y captura de cambios en PostgreSQL. Ejecutar agregaciones históricas en la capa analítica con límites de consulta y resultado. Medir p95 de escrituras con y sin snapshot inicial o carga de CDC. |

## Conexiones y procesos

Contar todas las réplicas de Odoo, workers HTTP, cron, proceso evented cuando
exista, procesos externos de jobs, administración, backups y consumidores de
datos. Estimar el techo de pools por proceso y destino, y contrastarlo con
sesiones activas y en espera bajo carga. En Odoo 18, `db_maxconn` limita cada
pool del proceso y hay configuración para evented y un pool separado cuando
se usa la ruta de solo lectura. Revisar el código de la serie instalada para
ver qué pools aplican y adónde apuntan. El techo de pools expresa capacidad,
mientras que conexiones abiertas y consultas activas son métricas distintas.

Ajustar los pools en conjunto con `max_connections`. Reservar accesos
administrativos y capacidad para mantenimiento y replicación. Aplicar límites
desde la aplicación/runner antes de subir el techo de PostgreSQL por reflejo.
Si se introduce PgBouncer, comprobar los modos de pooling con las funciones
de sesión, listeners de cola y conectores reales antes de desplegar.

### Ejemplo de capacidad entre contenedores

En un ejemplo ficticio, cuatro procesos HTTP con `db_maxconn=16` podrían
alcanzar conjuntamente 64 conexiones si saturan sus pools contra un mismo
servidor. Con `max_connections=60` habría que revisar el presupuesto incluso
antes de contar cron, evented y otros clientes. Este cálculo no predice la
concurrencia habitual. Medir sesiones activas por aplicación bajo carga.

Para el despliegue definido por el proyecto, comprobar en una sesión autorizada
que `db_host`, `db_port`, `db_user` y TLS coinciden con el servicio real. Mantener
`db_password` en el mecanismo de secretos de ese entorno. Revisar también qué
bases puede seleccionar la aplicación y qué otras instancias consumen conexiones
del mismo servidor.

## Memoria, I/O y mantenimiento

- **PostgreSQL.** Presupuestar buffers compartidos, procesos base, memoria de
  consultas activas, mantenimiento, caché del sistema y margen. `work_mem`
  se aplica por operación de un plan. Varias operaciones, sesiones y workers
  paralelos pueden consumirlo a la vez. Los hashes usan
  `work_mem × hash_mem_multiplier`. Calcular escenarios de concurrencia
  representativos. Frente a un spill, comparar el tiempo de I/O y el volumen
  de temporales antes de probar más memoria en una sesión de análisis acotada.
- **Odoo.** Medir el pico del contenedor y de los procesos en tareas reales.
  `limit_memory_soft` y `limit_memory_hard` son límites del servidor Odoo
  definidos por su serie y plataforma. Docker puede terminar el contenedor
  si el conjunto supera su cgroup. Considerar workers, proceso principal,
  cron, QWeb/PDF y payloads completos. Bajar el fan-out de recomputación,
  limitar exportaciones y ejecutar en lotes o fuera de la petición cuando
  la memoria se consume en el worker.
- **Autovacuum.** Medir tuplas muertas, antigüedad de transacciones, frecuencia
  de autovacuum/analyze y I/O antes de ajustar tablas calientes. Varios
  workers pueden consumir `autovacuum_work_mem` simultáneamente. Cuando
  vale `-1`, PostgreSQL usa `maintenance_work_mem` como referencia para
  cada worker de autovacuum. Examinar tanto inserciones como updates y deletes.
- **WAL/CDC.** Presupuestar producción de WAL, checkpoints, espacio y tiempo
  de recuperación. `max_wal_size` es un límite blando para checkpoints.
  Un slot atrasado puede retener WAL adicional. Antes de ajustar o cambiar un
  slot, identificar su consumidor, cuánto atraso tolera y cómo se resincroniza.
  Acordar RPO/RTO y ensayar restauración de PostgreSQL y filestore coherentes.

Comprobar antes/después con la misma carga y mezcla de operaciones. Incluir
latencia de contabilización bajo reportes, RAM pico por servicio, sesiones,
I/O, archivos temporales, espera de locks y retraso de replicación. Los
[perfiles ilustrativos](postgresql-profiles.md) ilustran variables, y el
[procedimiento de verificación](postgresql-verification.md) ayuda a medirlas.

- [Odoo 18, implementación de pools](https://github.com/odoo/odoo/blob/18.0/odoo/sql_db.py)
- [Odoo 18, despliegue](https://www.odoo.com/documentation/18.0/administration/on_premise/deploy.html)
- [PostgreSQL 17, recursos](https://www.postgresql.org/docs/17/runtime-config-resource.html)
- [PostgreSQL 17, replicación](https://www.postgresql.org/docs/17/runtime-config-replication.html)
