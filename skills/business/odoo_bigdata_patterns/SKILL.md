---
name: odoo-bigdata-patterns
description: Elegir patrones para lecturas, escrituras y reportes Odoo de gran volumen según filas tocadas, latencia, memoria y permisos medidos.
---
# Grandes volúmenes con semántica Odoo

Selecciona `design --workflow bigdata` con volumen medido. Contrasta dos tamaños con la misma
distribución, corte y concurrencia. Si la memoria crece con el total aunque el lote sea fijo,
revisa caché, prefetch, acumulación de resultados y exportador antes de aumentar recursos. Repite
el último lote y comprueba duplicados y omisiones.

Ejecutar `odoo-dev risk RUTA -v 19 --record-count 20000000 --strict` ajustando la serie y el volumen. Seguir el [procedimiento de riesgo y entrega](../../core/odoo_task_generation/references/development-workflows.md) según los hallazgos.


La cantidad total de filas no obliga a abandonar el ORM. Registrar serie,
operación, filas totales/tocadas, concurrencia, presupuesto y frescura esperada.
Conservar acciones de negocio, seguridad y consistencia de escrituras operativas.

## Referencias según tarea

- [decision-matrix.md](references/decision-matrix.md): escoger por operación.
- [batch-processing.md](references/batch-processing.md): lotes acotados y reanudables.
- [raw-sql.md](references/raw-sql.md): límites de seguridad y coherencia.
- [store-true-trap.md](references/store-true-trap.md): coste de recomputación.
- [anti-patterns.md](references/anti-patterns.md): fallos a detectar en revisión.
- [escalation-path.md](references/escalation-path.md): medición y criterios de aceptación.

Para ETL/CDC/ClickHouse consultar business/odoo_analytics_pipeline; para colas,
business/odoo_async_jobs. Usar modelos/reportes y UI nativos, sin cambiar core.

Fuentes: [performance Odoo](https://www.odoo.com/documentation/19.0/developer/reference/backend/performance.html)
y [ORM Odoo](https://www.odoo.com/documentation/19.0/developer/reference/backend/orm.html).


Para dimensionar PostgreSQL/Odoo o distinguir memoria del worker, PostgreSQL y
Docker, consultar la [skill de infraestructura](../../devops/odoo_infrastructure/SKILL.md).

Consulta los [casos de secuencias dispersas, reintentos y clasificación nula en informes](references/casos-volumen.md) cuando coincida el síntoma.
