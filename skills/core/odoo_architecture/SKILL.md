---
name: odoo-architecture
description: Diseñar addons operativos y analíticos Odoo con responsabilidades, dependencias y alcance de versión explícitos.
---

# Arquitectura

Para decidir dónde extender, localiza al propietario y a los consumidores con `odoo-dev graph
impact model:res.partner RUTA -v 19`. Si dos addons quedarían acoplados entre sí, considera un
tercer addon puente. Contrasta el mapa con la carga real en el registro y prueba la instalación
independiente cuando corresponda.

UI nativa (vistas/QWeb/OWL de la serie), servicios/modelos ORM, PostgreSQL y
filestore. Warehouse externo es otro sistema con consistencia y permisos propios,
no reemplazo transparente de ORM. Community incluye fabricación; no deducir
capacidades de una tabla genérica CE/EE: inspeccionar módulos instalados.

Crear solo directorios necesarios: models, security, views, data, tests y opcionales
wizard/report/controllers/static/migrations. Singular/plural depende de convención
local; no inventar prohibiciones de framework. Cada paquete Python se importa,
hooks se exportan como funciones del paquete; data ordena dependencias XML.

Model es persistente; TransientModel es temporal con limpieza configurable (no TTL
prometido de 24h); AbstractModel es reutilizable sin tabla propia. _auto=False no
significa automáticamente read-only: definir ACL y garantizar modelo de reporte.

noupdate protege registros de sobrescritura en upgrade normal; cambios posteriores
pueden requerir migración explícita. Código nuevo, esquema, datos y filestore deben
ser compatibles durante despliegue; revertir Git no revierte una migración de datos.
Ver core/odoo_new_application y business/odoo_analytics_pipeline.
