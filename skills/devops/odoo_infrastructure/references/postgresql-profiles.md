# Perfiles ilustrativos de PostgreSQL 17

Los siguientes escenarios son inventados para practicar el dimensionamiento.
La tabla aplica un 25 % inicial de memoria a buffers compartidos en un servicio
dedicado. Es una hipótesis que se debe contrastar con mediciones y otros
consumos del host. No representa servidores desplegados ni configuraciones listas
para copiar.

| Escenario ficticio | vCPU | RAM efectiva de PostgreSQL | Punto de partida para shared_buffers |
| --- | ---: | ---: | ---: |
| Laboratorio pequeño | 2 | 4 GiB | 1 GiB |
| Ensayo transaccional | 4 | 8 GiB | 2 GiB |
| Prueba de concurrencia | 8 | 16 GiB | 4 GiB |

## Qué conservar del diseño

- Separar límites, volumen persistente y configuración por entorno. Un Compose
  de app y otro de base pueden convivir si hay ownership claro, red privada,
  ruta de respaldo y recuperación probada. `pg_isready` comprueba que el servicio
  acepta conexiones, mientras que la conectividad desde Odoo, los esquemas y la
  restauración requieren comprobaciones propias.
- Si el Dockerfile incorpora `postgresql.conf` y se modifica ese archivo, reconstruir y recrear el contenedor en
  el entorno previsto, con el volumen correcto. Un reinicio reutiliza la imagen
  existente. Cuando se usa un archivo montado, comprobar si el parámetro basta
  recargarlo o requiere reinicio.
- Conservar la separación de decisiones. Desarrollo prioriza arranque y pruebas
  rápidas. Staging de carga necesita distribución de datos, límites de memoria,
  concurrencia y durabilidad comparables a producción. Una instancia dedicada a
  otro proyecto necesita su propio presupuesto.

## Qué recalcular antes de usar un perfil

- Con 32 consultas activas y dos ordenaciones de 16 MiB por consulta, solo
  las ordenaciones podrían demandar 1 GiB. Valorar también procesos paralelos,
  operaciones hash y memoria utilizada por otros servicios.
- Revisar el tamaño de `/dev/shm` y el límite de RAM del contenedor de forma
  independiente. Medir la presión de memoria durante reportes y tareas programadas.
- Presupuestar conexiones activas y reservas para tareas de mantenimiento.
  Contrastar los límites con los grupos de conexiones de todos los procesos.
- Si se plantea cambiar `synchronous_commit`, evaluar primero los requisitos
  de durabilidad y recuperación. Mantener en el ensayo las garantías exigidas
  por los flujos contables.
- Validar costes de E/S, paralelismo y autovacuum con planes y métricas de carga.

Revisar el [presupuesto conjunto con Odoo](postgresql-odoo-sizing.md) y
confirmar la [configuración efectiva](postgresql-verification.md) antes de
tomar decisiones con estos valores.

- [PostgreSQL 17, recursos](https://www.postgresql.org/docs/17/runtime-config-resource.html)
- [PostgreSQL 17, durabilidad y WAL](https://www.postgresql.org/docs/17/runtime-config-wal.html)
- [Docker Compose, límites del servicio](https://docs.docker.com/reference/compose-file/services/#mem_limit)
