---
name: odoo-core-development
description: Principios de implementación Odoo, decoradores y límites transaccionales; reutilizar guías específicas por versión.
---

# Desarrollo core-compatible

Extender addons, no editar core. Fields/vistas/modelos propios antes que overrides;
para override necesario comprobar firma, contrato multi-record, super y retorno.
model_create_multi está disponible en todas las series 15–19, no comienza en 16.
api.model recibe recordset; no es un classmethod Python.

Computes asignan valores derivados; constraints validan; acciones implementan el
workflow. No poner toda lógica en compute ni depender de onchange para imports:
valores de onchange pueden guardarse al enviar formulario, pero ORM no lo invoca.

Mantener transacción del framework, incluidos jobs. Logging con _logger, parámetros
perezosos y sin datos sensibles. No arreglar AccessError con sudo. Un usuario root
no sirve para probar aislamiento. Leer guías focales: models/odoo_orm_api,
models/odoo_model_patterns, models/odoo_constraints, models/odoo_transactions,
business/odoo_async_jobs y core/odoo_translation. No duplicar sus recetas aquí.
