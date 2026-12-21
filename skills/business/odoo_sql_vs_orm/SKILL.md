---
name: odoo-sql-vs-orm
description: Elegir ORM o SQL con autorización y medición; no sustituir operaciones de negocio por SQL.
---

# ORM o SQL

Mantén una consulta ORM como control en un conjunto pequeño. Antes de elegir SQL, compara filas y
totales bajo dos compañías, reglas restrictivas y registros archivados. Usa las aristas SQL del
mapa como pistas y comprueba el nombre de tabla real, especialmente si hay `_table` o `_auto =
False`.

CRUD operativo y transiciones: acciones de negocio y ORM. Onchange no se ejecuta
por CRUD; no confundirlo con constraints/computes. Agregaciones: API de la serie en
models/odoo_orm_api. Limitar campos y medir joins, consultas, memoria y filas tocadas.

SQL solo con motivo medido/expresividad necesaria y contrato de autorización.
`browse(ids)` tras SQL no retroactivamente autoriza el agregado ya calculado.
company_id no reproduce reglas de equipo/propietario. No exponer una consulta
contable agregada a todos los usuarios internos por comodidad.

Para reporting nativo: modelo propio _auto=False, ACL de lectura y reglas propias;
conservar moneda/compañía/grano y no sumar monedas diferentes. Ver
models/odoo_sql_views/references/live-views.md. Una vista no materializa ni mejora
por sí misma rendimiento. Warehouse/snapshot según carga medida y frescura admitida.
Para escrituras SQL excepcionales de migración ver models/odoo_transactions.
