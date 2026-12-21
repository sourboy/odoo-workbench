# Origen de la guía de infraestructura PostgreSQL y Odoo

Esta guía usa escenarios ficticios para explicar cómo estimar recursos de
PostgreSQL y Odoo. Las referencias públicas permiten verificar los parámetros.
Los límites reales, datos de conexión y mediciones de cada instalación deben
permanecer en la documentación privada del equipo.

Las correcciones más relevantes son el presupuesto de memoria efectivo,
la separación de `work_mem` y `shm_size`, el conteo de pools por proceso, la
durabilidad de `synchronous_commit` y el ciclo de reconstrucción de imágenes
con configuración incorporada. Los comandos de diagnóstico usan solo lecturas.

- [Skill de infraestructura](../skills/devops/odoo_infrastructure/SKILL.md)
- [Perfiles ilustrativos](../skills/devops/odoo_infrastructure/references/postgresql-profiles.md)
- [Dimensionamiento conjunto](../skills/devops/odoo_infrastructure/references/postgresql-odoo-sizing.md)
- [Verificación y diagnóstico](../skills/devops/odoo_infrastructure/references/postgresql-verification.md)

Las dos consultas diagnósticas expuestas por el MCP se ejecutaron en una
instancia temporal PostgreSQL 17.10, dentro de una transacción de solo lectura.
Esa comprobación cubre SQL y columnas de diagnóstico. La validación de los
perfiles requiere medir carga y configuración aplicada en el entorno objetivo.

## Enlaces de dimensionamiento consultados

- [Wiki de PostgreSQL](https://wiki.postgresql.org/wiki/Tuning_Your_PostgreSQL_Server).
  Guía general. El manual de PostgreSQL 17 prevalece para valores y semántica.
- [Guía de Cloudpepper](https://cloudpepper.io/blog/optimize-odoo-and-postgresql-performance-tuning-guide/).
  Referencia del repositorio para evaluar workers, RAM y pools. Los valores
  sugeridos dependen de su contexto y se validan con código y carga propia.
- [Caso de espacio en memoria compartida](https://stackoverflow.com/questions/56751565/pq-could-not-resize-shared-memory-segment-no-space-left-on-device).
  Ejemplo histórico de diagnóstico. Los límites se verifican en Docker y en el
  kernel según la documentación oficial.
- [PGTune](https://pgtune.leopard.in.ua/about).
  Comparador de perfiles según hardware y carga. La calculadora propia conserva
  los presupuestos de Odoo separados y explicita el escenario de memoria SQL.

El enlace antiguo de Docker Compose redirige a la referencia vigente de
[servicios de Compose](https://docs.docker.com/reference/compose-file/services/).
