# Calcular un punto de partida según el servidor

Usar `get_infrastructure_baseline` para dimensionar PostgreSQL 17 y workers
multiproceso de Odoo en Linux. El resultado distingue cálculos, datos
pendientes y ajustes que requieren otro análisis. Los parámetros impresos son
candidatos para una prueba en staging con la carga representativa.

## Datos para el cálculo

Recoger los recursos vistos por cada servicio. En Docker, inspeccionar
`HostConfig.Memory`, `NanoCpus` o cuota/período de CPU, `CpusetCpus` y
`ShmSize`. En Linux con cgroup v2, comprobar `memory.max`, `cpu.max` y
`cpuset.cpus.effective` del proceso y límites superiores que apliquen.
Un valor sin límite específico requiere presupuestar el host y las demás
cargas. En `cpu.max`, dividir cuota por período cuando la cuota es finita y
considerar además el conjunto efectivo de CPU. Para memoria, convertir bytes
a MiB dividiendo por 1 048 576. En un host compartido, asignar presupuestos
separados después de reservar recursos para los servicios restantes.

| Entrada | Cómo estimarla |
| --- | --- |
| `postgres_ram_mib`, `postgres_cpus` | RAM y CPU efectivas del contenedor dedicado o presupuesto reservado para PostgreSQL. |
| `peak_queries` | Consultas PostgreSQL activas a la vez durante el pico que se quiere sostener. Contar sesiones inactivas por separado al dimensionar conexiones. |
| `query_budget_mib` | Presupuesto restante para nodos de consulta tras descontar buffers, procesos base, mantenimiento, caché y margen. |
| `work_mem_units_per_query` | Presupuestos simultáneos de memoria del plan. Un sort cuenta como una unidad. Un hash cuenta según `hash_mem_multiplier`, redondeando hacia arriba. Incluir los procesos que pueden ejecutar esos nodos a la vez. Si aún no se conoce el plan, dejar pendiente. |
| `odoo_ram_mib`, `odoo_http_cpus` | RAM disponible para Odoo y CPU que puede dedicarse a HTTP después de considerar cron, colas y otras cargas. |
| `worker_peak_mib`, `odoo_reserved_mib` | Pico medido de un worker en el escenario y reserva para cron, evented, proceso principal, reportes auxiliares y margen. Contrastar la suma con el pico del cgroup. |

## Qué propone y por qué

- **`shared_buffers`.** Para un presupuesto dedicado de al menos 1 GiB,
  ensayar 25 % como punto de partida documentado por PostgreSQL. Con el
  ejemplo ficticio de 8 GiB daría **2048 MiB**, sujeto a medición.
- **`work_mem`.** Dividir el presupuesto de nodos entre consultas activas
  y unidades de memoria por consulta. El resultado describe el escenario,
  mientras que la propuesta inicial usa como máximo 4 MiB, el valor habitual
  de PostgreSQL 17. Ejemplo hipotético con 256 MiB de presupuesto, 16
  consultas y 8 unidades da **2 MiB**. Es una aproximación para un plan y
  concurrencia determinados. Medir temporales y latencia antes de subirlo.
- **Workers Odoo.** Limitar por la RAM que queda tras reservar los demás
  procesos y por la CPU asignada a HTTP. La primera prueba usa como máximo
  un worker por CPU entera disponible para HTTP, con un worker inicial
  posible para una fracción de CPU si cabe en memoria. Es una política
  conservadora para arrancar la medición. La carga I/O y CPU puede justificar
  otros valores, y se valida bajo concurrencia. Un resultado de cero por
  memoria deja el ajuste pendiente.
- **Ajustes aparte.** Verificar `max_connections` y `db_maxconn` con todos
  los pools por proceso y destino. Mantener valores efectivos de WAL,
  durabilidad, caché estimada, paralelismo, tiempos y límites de memoria de
  Odoo hasta medir qué ajuste hace falta y probarlo por separado.

El cálculo usa unidades binarias de memoria. Un cero de entrada indica dato
desconocido. No se infieren recursos a partir de la máquina que ejecuta el MCP.

## Cómo usar PGTune y las guías del repositorio

En PGTune seleccionar versión de PostgreSQL, Linux, uso dominante, RAM y
CPU efectivas, conexiones esperadas, almacenamiento y tamaño de datos. Para
una instancia de Odoo con contabilidad en PostgreSQL y reportes históricos en
ClickHouse, comparar con el perfil **OLTP** si predominan escrituras cortas
y con **mixed** si los reportes aún cargan PostgreSQL. La clasificación
depende del tráfico PostgreSQL, aunque el negocio genere muchos datos.
Tomar la salida como otra hipótesis para staging.

La guía de Cloudpepper aporta contexto de workers y pools. Contrastamos
los ajustes técnicos con el manual de la versión y el código de Odoo.
El mensaje `No space left on device` al ampliar un segmento
compartido sirve para investigar `/dev/shm`. El tamaño de ese montaje
se comprueba dentro del contenedor y el límite total de RAM se evalúa aparte.

- [PGTune, herramienta y fuentes](https://pgtune.leopard.in.ua/about)
- [PostgreSQL 17, parámetros de recursos](https://www.postgresql.org/docs/17/runtime-config-resource.html)
- [PostgreSQL 17, parámetros del planner](https://www.postgresql.org/docs/17/runtime-config-query.html)
- [Odoo 18, despliegue](https://www.odoo.com/documentation/18.0/administration/on_premise/deploy.html)
- [Docker, límites efectivos de CPU y memoria](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker Compose, shm_size](https://docs.docker.com/reference/compose-file/services/#shm_size)
