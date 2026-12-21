---
name: odoo-model-relations
description: Relaciones y Command API Odoo 15–19, con compañías, borrado y valores por defecto del modelo correcto.
---

# Relaciones

Many2one termina en `_id`; One2many/Many2many en `_ids`. Una One2many necesita
Many2one inversa. Elegir restrict/set null/cascade por propiedad del dato, no por
rendimiento. `check_company` comprueba consistencia, no sustituye reglas de acceso.

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "En modelo propio con _check_company_auto; definir analytics.event.line.event_id; importar fields."} -->
```python
seller_id = fields.Many2one("res.users", default=lambda self: self.env.user)
partner_id = fields.Many2one("res.partner", check_company=True)
line_ids = fields.One2many("analytics.event.line", "event_id")
```

Si seller apunta a res.partner, su default es env.user.partner_id, no env.user.
Para cambios x2many usar fields.Command (15–19); Command.set sustituye todas las
relaciones: no usarlo para añadir sin borrar relaciones existentes. En RPC JSON
usar las tuplas/listas de comandos. Probar ondelete, compañía, duplicados y ACL.
