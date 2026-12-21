---
name: odoo-analytics-pipeline
description: Diseñar ETL, CDC, ClickHouse o warehouse para analítica pesada de Odoo manteniendo transacciones, permisos y reportes nativos separados.
---
# Odoo y analítica de gran volumen

Incluye como pruebas una actualización tardía, dos eventos del mismo documento y una baja. Concilia
al mismo corte por compañía y moneda, y mide desfase. Si falla el origen analítico, prueba la
respuesta degradada sin lanzar automáticamente una consulta ilimitada contra la base de Odoo.

Odoo conserva modelos operativos y sus acciones de negocio. Un warehouse es una
opción para consultas históricas/repetitivas medidas que compiten con la carga
operativa, no una obligación por alcanzar cierto número de filas.

## Contrato antes de construir

Definir grano, identificadores origen/compañía, unidad, moneda, zona horaria,
retención, latencia máxima y reconciliación. Separar fecha del evento de fecha de
actualización. Nunca reutilizar IDs externos como IDs de tablas Odoo.

Para extracción incremental revisar [references/incremental.md](references/incremental.md).
Para resultados nativos usar modelo resumen persistente con fecha de corte, ACL y
reglas, acciones y pivot/graph; o un servicio de consulta acotado con autorización
explícita. No alterar CRUD de modelos core para simular un backend ClickHouse.

## Acceso y operación

El warehouse no aplica `ir.rule`: diseñar autorización de lectura y exportación,
roles mínimos, compañías y filtros desde el servidor; no confiar en company_id del
cliente. Las reglas fuente por propietario/equipo pueden impedir publicar un agregado
compartido: diseñar audiencias o recomputar dentro del alcance autorizado.

Guardar credenciales fuera de código y casos. Registrar lag, errores, filas,
duplicados, watermark y controles de conciliación. Mostrar fecha de actualización
en la UI; definir comportamiento si la fuente está caída. No hacer escrituras
SQL en tablas operativas para sincronizar resultados.


Para dimensionar el impacto del snapshot inicial y la retención de WAL en la
base operativa, consultar el [presupuesto PostgreSQL con Odoo y ClickHouse](../../devops/odoo_infrastructure/references/postgresql-odoo-sizing.md).

Consulta los [casos de paginación, bajas lógicas, corte y desconexión de ClickHouse](references/casos-clickhouse.md) cuando coincida el síntoma.
