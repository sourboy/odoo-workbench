# Savepoints

Usar el context manager de Odoo para sincronizar DB y caché; no emularlo con SQL
SAVEPOINT/ROLLBACK. Capturar excepciones fuera del with para que __exit__ revierta.

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Método privado de modelo propio; solo si se permite aceptación parcial; limitar lotes y datos de error."} -->
```python
from odoo.exceptions import ValidationError

def _try_one(self, values):
    try:
        with self.env.cr.savepoint():
            record = self.create(values)
        return record, None
    except ValidationError as exc:
        return self.browse(), str(exc)
```

No capturar Exception indiscriminadamente; un error de programación debe fallar el
job. Muchos savepoints también cuestan; medir. Un savepoint no revierte un email
ni una llamada HTTP y no resuelve aislamiento de transacciones concurrentes.
