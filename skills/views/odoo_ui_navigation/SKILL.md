---
name: odoo-ui-navigation
description: Acciones y menús nativos Odoo con view_mode por serie, dependencias y permisos.
---

# Navegación

Reutilizar raíz funcional existente, agrupar por flujo y dejar huecos en sequence.
Poca profundidad ayuda usabilidad pero no es restricción técnica de tres niveles.
Definir acciones antes de menús, grupos antes de ACL. Domain/context facilitan UX,
no autorizan acceso. No usar search_default_<filtro> sin definir el filtro.

<!-- odoo-example: {"versions": [15, 16, 17], "level": "source-reviewed", "requires": "Fragmento de archivo data XML con raíz odoo."} -->
```xml
<record id="action_analytics_contacts" model="ir.actions.act_window">
    <field name="name">Company contacts</field>
    <field name="res_model">res.partner</field>
    <field name="view_mode">tree,form</field>
    <field name="domain">[("is_company", "=", True)]</field>
</record>
```

<!-- odoo-example: {"versions": [18, 19], "level": "source-reviewed", "requires": "Fragmento de archivo data XML con raíz odoo."} -->
```xml
<record id="action_analytics_contacts" model="ir.actions.act_window">
    <field name="name">Company contacts</field>
    <field name="res_model">res.partner</field>
    <field name="view_mode">list,form</field>
    <field name="domain">[("is_company", "=", True)]</field>
</record>
```

binding_view_types usa list/form como tipos de binding; no reemplazar ciegamente
cada aparición de list por tree en 15–17. Menús para usuarios autorizados y reglas
en modelo. target=new para wizard, current para navegación normal.
