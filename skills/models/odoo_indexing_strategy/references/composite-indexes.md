# Índices compuestos

Orden según igualdades, rangos, ordenación, prefijos reutilizables y distribución;
no existe ley "más selectivo primero" para todos los casos. Una columna de baja
cardinalidad puede ayudar en índice parcial o compuesto según consulta.

15–18: gestionar índices adicionales en instalación/migración usando helper/SQL de
serie revisado. 19 dispone de models.Index y UniqueIndex; no afirmar que ORM no
soporta índices compuestos. Crear índice CONCURRENTLY exige conexión fuera de
bloque transaccional normal: no copiar a init() ni hacer commit para hacerlo caber.

<!-- odoo-example: {"versions": [19], "level": "source-reviewed", "requires": "Dentro de modelo propio con ambos campos; from odoo import models; instalación normal puede bloquear escrituras."} -->
```python
_company_date_idx = models.Index("(company_id, event_date)")
```
