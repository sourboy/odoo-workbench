---
name: odoo-views-basic
description: Vistas form/list/search/pivot según serie Odoo; separar tree/list y attrs de expresiones directas.
---

# Vistas por serie

15–16 usan tree y attrs/states. 17 conserva tree pero usa expresiones Python en
invisible/readonly/required. 18–19 usan list. Registrar vistas en manifest y usar
campos existentes; una vista o dominio no sustituye ACL/reglas.

## Lista de contactos (arquitectura, no registro ir.ui.view completo)

<!-- odoo-example: {"versions": [15, 16, 17], "level": "source-reviewed", "requires": "Arquitectura para res.partner, dentro de field arch en ir.ui.view."} -->
```xml
<tree string="Contacts">
    <field name="name"/>
    <field name="country_id"/>
</tree>
```

<!-- odoo-example: {"versions": [18, 19], "level": "source-reviewed", "requires": "Arquitectura para res.partner, dentro de field arch en ir.ui.view."} -->
```xml
<list string="Contacts">
    <field name="name"/>
    <field name="country_id"/>
</list>
```

## Modificadores

<!-- odoo-example: {"versions": [15, 16], "level": "source-reviewed", "requires": "Formulario res.partner; is_company debe estar en la vista."} -->
```xml
<field name="vat" attrs="{'invisible': [('is_company', '=', False)]}"/>
```

<!-- odoo-example: {"versions": [17, 18, 19], "level": "source-reviewed", "requires": "Formulario res.partner; is_company debe estar en la vista."} -->
```xml
<field name="vat" invisible="not is_company"/>
```

En listas, column_invisible oculta columna según contexto/parent, no condición de
cada fila. En search usar filtros de negocio y group_by sobre campos agrupables;
pivot/graph no agrupan computes no almacenados automáticamente. Limitar dimensiones,
definir medidas y moneda. --dev=xml no reemplaza actualizar registros de vistas
con -u en base de desarrollo; QWeb y vistas almacenadas no tienen igual recarga.
