# Decidir por operación

| Trabajo | Primera opción | Escalar cuando |
| --- | --- | --- |
| Crear/actualizar operaciones | ORM y acciones existentes, lotes acotados | Tiempo o memoria requieren jobs reanudables |
| Buscar en tablas grandes | Dominio selectivo, campos limitados, índices medidos | Plan de consulta demuestra un problema |
| Totales agrupados | Agregación ORM, API exacta por versión | Join/cálculo no expresable o coste medido excesivo |
| Reportes repetitivos | Modelo reporte con permisos y pivot/graph | Snapshot/warehouse satisface frescura y reduce coste |
| Exportar | Paginación estable y generación acotada | Job persistente para evitar timeout/memoria excesiva |

Tamaño de lote inicial configurable; ajustar por coste, no por un umbral universal.
No apagar prefetch automáticamente ni eliminar store=True por tamaño de tabla.
