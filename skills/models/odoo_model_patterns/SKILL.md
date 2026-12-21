---
name: odoo-model-patterns
description: Patrones de recordsets, validación de acceso y extensión segura para métodos públicos Odoo.
---

# Patrones de modelo

`browse(ids)` construye un recordset: no comprueba existencia ni autorización.
`exists()` solo comprueba existencia. `ensure_one()` solo cardinalidad.
Métodos públicos pueden llamarse por RPC sin pasar por botones; validar parámetros,
operación, estado y permisos. No HTML-escapar entradas de forma genérica: validar
el tipo y escapar según el destino. Mantener acciones de negocio, no escribir state.

## Comprobación explícita antes de efectos externos

<!-- odoo-example: {"versions": [15, 16, 17], "level": "source-reviewed", "requires": "records obtenido y validado en método del addon; comprobar también campos/acción de negocio."} -->
```python
records.check_access_rights("write")
records.check_access_rule("write")
```

<!-- odoo-example: {"versions": [18, 19], "level": "source-reviewed", "requires": "Comprueba ACL y reglas; no sustituye validación de campos ni autorización específica de acción."} -->
```python
records.check_access("write")
```

`sudo()` activa modo superusuario sin cambiar necesariamente env.uid. Evitarlo
como remedio para AccessError. Cron usa su user_id configurado, no siempre root.
with_context(dict) puede reemplazar contexto: elegir conscientemente entre reemplazo
y combinación. No tratar una limitación de UI o un dominio del cliente como permiso.
