---
name: odoo-wizards
description: Wizards TransientModel con ACL, contexto validado y solicitudes persistentes para trabajo largo.
---

# Wizards

TransientModel se limpia periódicamente; no prometer 24 horas de vida. Usar ACL
explícita para grupos autorizados y validar permisos sobre registros destino.
active_ids/active_model/default_* son contexto del cliente y no son autorización.
No relacionar durablemente un modelo persistente a un transient.

Un wizard muestra formulario target=new y devuelve acción o cierre. Para imports
big data validar tamaño/formato y crear solicitud persistente con solicitante,
compañías y parámetros. El job no depende de que el wizard sobreviva.

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Método de TransientModel, sin efectos de negocio."} -->
```python
def action_close(self):
    self.ensure_one()
    return {"type": "ir.actions.act_window_close"}
```

Conservar contexto existente al abrir acciones si se necesita lang/tz/compañías;
no introducir IDs no autorizados. Probar defaults, cancelación, RPC directo,
revocación de permisos y descarga de resultados por otro usuario.
