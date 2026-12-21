# Flush, invalidación y recomputación

15: Model.flush(fnames, records) e invalidate_cache(fnames, ids).
16–19: flush_model/flush_recordset e invalidate_model/invalidate_recordset.
No existen recetas universales env.flush() o refresh_recordset().

SQL SELECT dependiente de escrituras pendientes necesita flush. Para DML controlado:
flush antes, SQL parametrizado con RETURNING id, invalidar registros afectados y
modified(campos) para dependencias; aun así NO se ejecutan acciones de negocio,
tracking ni controles ORM. No usar esta receta para modificar estados operativos.

<!-- odoo-example: {"versions": [16, 17, 18, 19], "level": "source-reviewed", "requires": "Secuencia parcial para coherencia tras DML controlado; insertar SQL y seleccionar afectados requiere diseño separado. No ejecuta SQL aquí."} -->
```python
records.flush_recordset(["name"])
records.invalidate_recordset(["name"])
records.modified(["name"])
```

Invalidar un recordset vacío no equivale a invalidar todo el modelo. Una invalidación
no cambia el snapshot de aislamiento: releer en la misma transacción no garantiza
ver un commit concurrente. Evitar flush después de SQL si puede sobrescribirlo.
