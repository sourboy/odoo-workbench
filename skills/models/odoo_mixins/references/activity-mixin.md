# Actividades

mail.activity.mixin requiere mail. No declarar calendar si no se usa capacidad suya.
No copiar campos/métodos incompletos del mixin; la actividad programada no tiene
estado done en activity_state del mixin como receta universal.

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "records autorizado de modelo con mail.activity.mixin; importar fields; evitar duplicados al reintentar."} -->
```python
records.activity_schedule(
    "mail.mail_activity_data_todo",
    date_deadline=fields.Date.today(),
    summary="Review analytics result",
    user_id=self.env.user.id,
)
```

El primer argumento es XML ID del tipo, no activity_type_id='todo'. Para completar
verificar activity_feedback en la rama; no inventar activity_done. Probar duplicados,
usuarios, fecha y generación de mensajes.
