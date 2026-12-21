# Lotes reanudables

Patrón ilustrativo para un método privado en un modelo propio con `_process_batch`
implementado e idempotente. No es un addon listo para instalar.

```python
from odoo.osv import expression

def _process_page(self, domain, last_id=0, batch_size=500):
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    page = self.search(
        expression.AND([domain, [('id', '>', last_id)]]),
        order='id', limit=batch_size,
    )
    if not page:
        return last_id, False
    next_id = page[-1].id
    page._process_batch()
    return next_id, True
```

Una invocación procesa una página. El job/cron guarda checkpoint junto al resultado
en su transacción; el framework confirma al completar. Para acotar una ejecución
capturar un máximo ID inicial; nuevas filas quedan para la siguiente ejecución.
Si filas antiguas pueden volver a ser elegibles, usar estado pendiente o ventana
incremental, no avanzar un cursor para siempre. Probar dos workers y reintentos.

No usar OFFSET al cambiar registros que participan del dominio: se omiten filas.
No basta un bucle por lotes para reducir duración de transacción. No hacer commits
manuales en métodos de negocio. Mantener prefetch; desactivar chatter solo si los
requisitos funcionales/auditoría lo permiten. No existen flags universales para
omitir validaciones u onchange del ORM. Para importación usar `create(vals_list)`
y claves idempotentes; no forzar precios/estados saltando lógica nativa.
