---
name: odoo-migrations
description: Migraciones Odoo por serie con coherencia de datos, helpers verificados y pruebas de upgrade.
---

# Migraciones

Usa `analyze --from-version 17 --before ANTERIOR -v 19` con las dos fuentes registradas y las
series reales. Compara ambos mapas para detectar símbolos perdidos. Ensaya el recorrido de
actualización previsto y su recuperación sobre una copia, incluyendo saldos y adjuntos. No deduzcas
compatibilidad de una instalación limpia.

Versionar cambios de schema/datos y crear migrations/<versión destino>/pre-*.py,
post-*.py o end-*.py según fase. Registrar versión origen y destino; no usar post-init
como si se ejecutara en todos los upgrades. No necesita __init__ en directorio de
scripts de migración. Un cambio noupdate o seguridad puede requerir migración.

Antes: restore ensayado de DB+filestore y ensayo sobre copia anonimizada. Renombrar
campo implica metadatos/referencias y posiblemente XML IDs, no solo columna SQL.
Helpers OpenUpgrade tienen firmas propias por release: no inventar env=None,
field_spec de tres elementos o llamar set_xml_ids_noupdate_value para resetear secuencia.
Usar herramientas del proyecto exacto y leer su implementación.

Después: conciliación por compañía/moneda, constraints, IDs, ACL, jobs y reportes.
Grandes backfills necesitan plan de locks/tiempo/disco; no dejar schema a medias
mediante commits manuales. No presentar rollback de código como rollback de datos.
