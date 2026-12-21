# Casos de diseño (ilustrativos, no benchmarks ni implementaciones certificadas)

## Campo de clasificación en ventas

Añadir un Selection con `_inherit = "sale.order"`, heredar el formulario y la
búsqueda; mantener confirmación, facturación y permisos existentes. No sobrescribir
`create` o `write` para una etiqueta que no altera el ciclo de negocio. Validar
instalación y upgrade con el XPath real de la rama instalada.

## Rentabilidad mensual con millones de líneas

Definir grano compañía/mes/moneda y reglas de acceso. Probar agregación ORM con
filtro temporal y medir. Si no cumple el presupuesto, separar un modelo de reporte
con snapshot incremental o warehouse. Mantener pivot/graph nativos sobre un resumen
acotado; abrir el detalle con dominio y permisos del usuario. Probar conciliación,
redondeo, abonos, varias compañías y movimientos tardíos. No sobreescribir `read_group`
del modelo contable global para servir un dashboard.

## Importación masiva de eventos

Modelo propio para eventos con clave única por sistema externo y compañía.
Validar y crear por lotes, procesar con jobs reintentables; guardar checkpoint y
estado en modelo persistente. No usar SQL para insertar facturas ni confirmar
pedidos: ejecutar las acciones de negocio existentes. Duplicar el mismo lote debe
producir el mismo resultado sin duplicar efectos.
