---
name: odoo-fields
description: Definir campos y computes según serie Odoo; medir almacenamiento, dependencias y consultas antes de optimizar.
---

# Campos por versión

Antes de cambiar tipo o almacenamiento, consulta `graph impact field:MODELO.CAMPO` en la revisión
actual y en la anterior. Estima filas que recomputarán, verifica dependencias discontinuas y
comprueba permisos del cálculo con un usuario restringido. Confirma también vistas y dominios
dinámicos que el grafo no puede resolver.

| API | 15 | 16–17 | 18–19 |
| --- | --- | --- | --- |
| precompute / fields.Json / Properties | no asumir disponibles | disponibles | disponibles |
| Agregación por defecto | group_operator | group_operator | aggregator |
| company_dependent | ir.property | ir.property | JSONB por compañía, fallback ir.default |
| Tipos de index | booleano | btree/btree_not_null/trigram | btree/btree_not_null/trigram |

`btree_not_null` es un índice parcial, NO añade NOT NULL. `required=True` define
obligatoriedad, con restricciones según tipo de campo. `readonly` en vista no
es autorización. Binary puede usar attachment; no asumir siempre BYTEA.

## Compute almacenado

No eliminar store=True por tamaño de tabla: medir fan-out, frecuencia de escritura,
backfill y consultas. Dependencias completas; precompute puede empeorar creación
individual y no equivale a default. Un compute debe asignar todos los registros.

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Modelo propio sin moneda; añadir ACL/reglas y pruebas de negocio."} -->
```python
from odoo import api, fields, models

class AnalyticsMeasure(models.Model):
    _name = "analytics.measure"
    _description = "Analytics Measure"

    quantity = fields.Float()
    unit_value = fields.Float()
    value = fields.Float(compute="_compute_value", store=True)

    @api.depends("quantity", "unit_value")
    def _compute_value(self):
        for record in self:
            record.value = record.quantity * record.unit_value
```

## Búsqueda, fechas y seguridad

Para no almacenados usar `search="_search_<campo>"` y un dominio equivalente para
TODOS los operadores admitidos; 19 normaliza operadores antes de invocar search.
No inventar `_order` sobre computes no almacenados ni sobrescribir `_search`
global para ello. Comparar Date con date y Datetime con datetime; una condición
"vencido hoy" necesita política de zona horaria y no debe almacenarse sin refresco.
Los campos relacionados o compute_sudo pueden revelar datos fuente: revisar grupos
y alcance. Onchange mejora el formulario; import/ORM no lo ejecutan automáticamente.
