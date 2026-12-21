---
name: odoo-performance-patterns
description: Medir y corregir consultas N+1, recomputaciones, consumo de memoria y latencia Odoo sin perder reglas de negocio ni permisos.
---
# Optimización basada en evidencia

Registrar operación, serie, datos representativos, usuario/compañías, consultas,
tiempo, memoria y concurrencia. Comparar con el mismo dataset y estado de caché.
No elegir SQL por el tamaño total de la tabla. Consultar
business/odoo_bigdata_patterns/references/decision-matrix.md para la decisión.

## ORM

- Agrupar consultas fuera de bucles y conservar prefetch. `browse()` no equivale
  por sí mismo a una consulta: medir accesos a campos y carga efectiva.
- Crear con lista de valores y escribir recordsets cuando la semántica lo permite.
  No añadir un override de create solo para usar create(vals_list).
- Agregar con API de la serie y dominio autorizado; no cargar todos los registros
  para sumar en Python. Limitar campos y paginar exportes completos.
- Computes con dependencias precisas y completas; store=True según necesidades
  de consulta y coste de recomputación, no un umbral de filas universal.
- Desactivar tracking solo cuando auditoría y comportamiento lo permiten; nunca
  usar flags como sustituto de validación ni desactivar prefetch por defecto.

## Base de datos

Evaluar planes de consultas representativas antes/después; índices por selectividad,
orden y combinaciones reales. Medir coste de escritura y espacio. No indexar todo.
EXPLAIN ANALYZE ejecuta consultas: analizar DML en un entorno controlado.
Particionar tablas core requiere diseño de claves/constraints y compatibilidad
con upgrade; no recomendarlo automáticamente por número de filas.

SQL directo requiere contrato de autorización; company_id no reproduce reglas
fuente. Ver business/odoo_bigdata_patterns/references/raw-sql.md.

## Ejecución y UI

Una página por job/cron para trabajo largo, checkpoint persistente e idempotencia.
Lotes en un único bucle no acortan por sí solos la transacción. No commits manuales.
Usar vistas y acciones nativas; medir RPC y payload antes de introducir OWL propio.

Ajustar workers, conexiones y memoria por carga real; work_mem se multiplica por
operaciones y sesiones concurrentes. No aplicar fórmulas universales sin capacidad
medida. Monitorear latencia, locks, errores y lag de jobs.

## Aceptación

Pruebas de resultado y permisos equivalentes; consultas/memoria/latencia dentro
del presupuesto; comportamiento con concurrencia, retries y actualización del addon.
Detener optimización al cumplir el objetivo.

Fuente: [Performance Odoo](https://www.odoo.com/documentation/19.0/developer/reference/backend/performance.html).
