---
name: odoo-ui-improvements
description: Widgets, smart buttons y orden nativos con accesibilidad y consultas acotadas.
---

# UI nativa

Usar statusbar, many2many_tags, monetary con currency_id y handle con sequence
cuando expresan el dato. _order estable incluye id como desempate. No mostrar todos
los registros relacionados para construir un contador; agregar por lote con API
de la serie y permisos del usuario. Un contador sudo puede filtrar información.

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Dentro de sheet; modelo define analysis_count y action_open_analysis, ambos respetan permisos."} -->
```xml
<div class="oe_button_box" name="button_box">
    <button name="action_open_analysis" type="object" class="oe_stat_button" icon="fa-bar-chart">
        <field name="analysis_count" widget="statinfo" string="Analyses"/>
    </button>
</div>
```

Inline x2many: tree en 15–17, list en 18–19. No añadir grupos vacíos para simetría
si empeoran flujo. Probar teclado, tamaños, etiquetas, permisos y carga con datos reales.
