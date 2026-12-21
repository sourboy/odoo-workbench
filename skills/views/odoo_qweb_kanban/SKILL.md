---
name: odoo-qweb-kanban
description: Tarjetas kanban y QWeb por versión; escape seguro y campos declarados.
---

# Kanban

15–17: plantilla kanban-box. 18–19: card para código nuevo. No trasladar sin revisar
las clases/estructura legacy. QWeb de kanban y OWL no son intercambiables.

<!-- odoo-example: {"versions": [15, 16, 17], "level": "source-reviewed", "requires": "Arquitectura mínima para res.partner; verificar estilo en cliente de la serie."} -->
```xml
<kanban>
    <templates>
        <t t-name="kanban-box">
            <div class="oe_kanban_global_click"><field name="name"/></div>
        </t>
    </templates>
</kanban>
```

<!-- odoo-example: {"versions": [18, 19], "level": "source-reviewed", "requires": "Arquitectura mínima para res.partner."} -->
```xml
<kanban>
    <templates>
        <t t-name="card"><field name="name"/></t>
    </templates>
</kanban>
```

Declarar campos usados en expresiones record.<campo>.raw_value. t-out escapa
texto por defecto: NO significa HTML confiable; evitar marcar contenido externo
como seguro. No convertir todo QWeb a OWL. Definir agrupación por etapa solo cuando
la escritura mediante drag/drop sea un workflow autorizado.
