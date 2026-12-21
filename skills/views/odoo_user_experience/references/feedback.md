# Feedback, avisos temporizados y procesos largos

| Resultado | Respuesta adecuada |
| --- | --- |
| Operación breve confirmada | Notificación breve de éxito con resultado específico. Usar el cierre nativo. |
| Falta un dato o una regla impide continuar | Mensaje de validación accionable en el flujo. Dejar claro qué dato necesita corregirse. |
| Acción destructiva o irreversible | Confirmación o wizard con alcance y consecuencia. La autorización se vuelve a comprobar en servidor. |
| Proceso largo aceptado | Estado persistente: en cola, en progreso, listo o fallido. Indicar cómo recuperar el resultado o reintentar. |
| Aviso que requiere actuación posterior | Estado o actividad recuperable. Un aviso persistente puede complementar el registro cuando el usuario sigue en pantalla. |

## Aviso breve desde Python en Odoo 18 y 20.0

Este fragmento se devuelve al final de una acción de botón que ya ejecutó
correctamente la operación. El feedback describe ese resultado.

<!-- odoo-example: {"versions":[18,20],"level":"source-reviewed","requires":"Dentro de un método de botón Odoo 18 o 20.0, con `from odoo import _`; la operación autorizada ya terminó. Probar con el cliente web."} -->
```python
return {
    "type": "ir.actions.client",
    "tag": "display_notification",
    "params": {
        "title": _("Importación completada"),
        "message": _("Los registros están disponibles en la lista."),
        "type": "success",
        "sticky": False,
    },
}
```

En Odoo 18 `sticky=False` permite el cierre automático. La acción Python
`display_notification` solo reenvía ciertas opciones. Su implementación en
ambas ramas **omite `autocloseDelay`**. Si de verdad hace falta controlar el
tiempo desde Owl, el servicio JS de notificación en 18 acepta
`autocloseDelay` en milisegundos. Verificar ambos contratos antes de
reutilizar parámetros en otra serie. Evitar un temporizador fijo para
información crítica o para decidir cuándo una operación terminó.

No mover el foco por un éxito rutinario. Si se crea una interfaz propia,
comprobar que el cambio de estado es perceptible con tecnología de asistencia.
Evitar color como único indicador y HTML basado en texto de usuario.

- [Odoo 18, referencias JavaScript y notificaciones](https://www.odoo.com/documentation/18.0/developer/reference/frontend/javascript_reference.html)
- [Odoo 18, acción display_notification](https://github.com/odoo/odoo/blob/18.0/addons/web/static/src/webclient/actions/client_actions.js)
- [Odoo 18, servicio de notificaciones](https://github.com/odoo/odoo/blob/18.0/addons/web/static/src/core/notifications/notification_service.js)
- [W3C, mensajes de estado](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)
