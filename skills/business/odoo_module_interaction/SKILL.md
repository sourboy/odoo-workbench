---
name: odoo-module-interaction
description: Verificación de cambios, impacto y regresión entre módulos, dependencias, reportes y acciones nativas.
---

# Integración entre módulos

Ejemplo de impacto inverso en la serie elegida · `odoo-dev graph impact field:res.partner.name RUTA
-v 19 --depth 3`. Recorre campos calculados, vistas y reportes consumidores. Si el campo se
eliminó, consulta también la base anterior. Distingue referencias extraídas e inferidas y revisa si
se truncó el resultado. Prueba los consumidores en conjunto.

## Verificación de cambios

Ejecutar `odoo-dev impact . -v 19 --strict` desde la raíz compartida, con la
serie real y una referencia anterior al cambio. En un PR pasar `--base SHA`.
Para dos carpetas usar `get_change_impact`. Revisar las cadenas de dependencias
y renderizar los reportes afectados. Consultar el [procedimiento y el ejemplo
de regresión](references/change-impact.md) para interpretar los resultados.

## Dependencias y lógica

Usar addon puente cuando dos módulos deben seguir independientes. Declarar depends
de todos los modelos/XML IDs usados. Preferir hook o acción existente a override
central. Si se extiende acción: firma de serie, super y retorno conservados; efectos
idempotentes ante repetición o reintento de transacción.

Para facturas usar API de facturación de ventas cuando la operación deriva de una
venta. Una factura propia necesita compañía, diario, moneda, impuestos y producto
correctos; las líneas comerciales van en invoice_line_ids, no un ejemplo incompleto
de line_ids contables. No crear facturas sin referencia durable que impida duplicados.

fields.Command existe en 15–19; usar comandos de relaciones en ORM, listas numéricas
en JSON-RPC. No insertar movimientos por SQL. Debug con _logger y skill
 devops/odoo_debugging; no print ni volcar credenciales/payloads completos.
