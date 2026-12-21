---
name: odoo-actions-buttons
description: Acciones y botones Odoo con autorización backend y estados válidos, sin reemplazar workflows nativos.
---

# Botones y acciones

`type="object"` invoca método público del modelo; `type="action"` referencia acción
por XML ID. No asumir que visibilidad, groups o confirm protegen el método RPC.
Validar permisos, estado y parámetros antes de efectos; preservar acción de negocio.
`ensure_one` solo para operación realmente individual. Retorno según contrato:
acción, cierre, False o valor documentado; no exigir True a todo método público.

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Dentro de vista de modelo que implementa action_open_analysis con autorización backend."} -->
```xml
<button name="action_open_analysis" type="object" string="Analysis"/>
```

Botones de lista usan tree en 15–17 y list en 18–19. Para visibilidad dinámica
consultar views/odoo_views_basic. Trabajos largos crean solicitud persistente y
notificación; no ejecutar millones de filas dentro de la petición HTTP.
