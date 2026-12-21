---
name: odoo-inheritance
description: Extender modelos y vistas sin copiar core, distinguiendo extensión, modelo nuevo y delegación.
---

# Herencia

`_inherit` sin `_name` extiende modelo; `_name` propio más `_inherit` crea modelo
nuevo. `_inherits` delega campos mediante Many2one y no hereda automáticamente
métodos del padre. No usar `_name="sale.order"` para sustituir ventas.

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Addon dependiente de base; añadir restricciones de grupo si el dato es sensible."} -->
```python
from odoo import fields, models

class ResPartner(models.Model):
    _inherit = "res.partner"

    analytics_reference = fields.Char(copy=False)
```

Campos y vistas primero; si un hook requiere override, verificar firma, super y
retorno de la serie instalada. No añadir overrides que solo llaman super.
XPath por atributos técnicos (`name`), nunca `@string` traducible. No confundir
herencia de ir.ui.view con edición de acciones. Elegir un anclaje único y probar
instalación/upgrade con las otras vistas heredadas instaladas.
