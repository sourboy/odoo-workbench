# Modelo de reporte SQL

_auto=False no crea tabla automática. Gestionar la relación SQL mediante init o
mecanismo de serie verificado; no anular _auto_init con pass. Campos readonly ayudan
UI pero no prohíben escritura por API: ACL de lectura y autorización propia.

ID debe ser entero único, no nulo y con identidad adecuada. MIN(id) puede servir
para grupos disjuntos de consulta puntual, pero cambia si desaparece el mínimo;
ROW_NUMBER también puede cambiar. Para referencias durables usar tabla resumen con
ID persistente y clave de negocio única. No usar DROP CASCADE genérico al actualizar.

Grano explícito: compañía, periodo, moneda y dimensiones de seguridad. No agregar
amount_total de ventas de varias monedas ni asumir sale.order.active. Una vista
no materializa, no da velocidad gratis y no hereda reglas de tablas fuente.
Ver security.md y materialized-views.md antes de exponer pivot, drill-down o export.
