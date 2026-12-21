---
name: odoo-multi-company
description: Aislar compañías y validar relaciones en Odoo 15–19 sin confundir contexto, consistencia y permisos.
---

# Multiempresa

Prueba explícitamente una compañía, varias permitidas y un registro perteneciente a otra compañía.
Repite con el mismo usuario tras cambiar la compañía activa. Comprueba que el rechazo no deja datos
relacionados ni adjuntos visibles, incluso si el flujo pasa por un método elevado.

Distinguir env.company (principal), env.companies (habilitadas en contexto) y las
compañías asignadas al usuario. with_company cambia compañía principal y puede
ampliar el conjunto del contexto; NO concede acceso ni limita por sí solo a una.
Usar usuario autorizado y dominio por compañía cuando se procesan lotes.

En modelo propio con pertenencia obligatoria:

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Dentro de modelo propio; importar fields; no poner check_company en company_id."} -->
```python
_check_company_auto = True
company_id = fields.Many2one(
    "res.company", required=True, default=lambda self: self.env.company,
)
partner_id = fields.Many2one("res.partner", check_company=True)
```

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Modelo analytics.event registrado; ACL separada; regla global sin groups."} -->
```xml
<record id="analytics_event_company_rule" model="ir.rule">
    <field name="name">Analytics event: enabled companies</field>
    <field name="model_id" ref="model_analytics_event"/>
    <field name="domain_force">[("company_id", "in", company_ids)]</field>
</record>
```

Solo permitir company_id=False si compartir el dato es un requisito. Reglas globales
intersectan y reglas de grupos se unen dentro del límite global; sudo las omite.
check_company permite determinadas relaciones compartidas según modelo; no es una
igualdad rígida ni garantiza confidencialidad. Evitar aplicarlo a res.currency como
si todas las monedas pertenecieran a una compañía. Probar dos compañías, usuario
sin acceso, cambio de contexto y grupos combinados. No asumir res.company.active.
company_dependent cambia almacenamiento en 18: leer/escribir con ORM y with_company,
no consultar ir.property en todas las versiones.
