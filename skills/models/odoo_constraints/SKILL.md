---
name: odoo-constraints
description: Constraints SQL/Python y ondelete por versión; unicidad resistente a concurrencia y migraciones de datos.
---

# Constraints

15–18: `_sql_constraints`. 19: declarar `models.Constraint` en atributo que
empiece por `_`. Revisar datos existentes y nombre físico antes de migrar.
Una búsqueda en `@api.constrains` NO garantiza unicidad concurrente y puede estar
filtrada por permisos. Para unicidad activa usar índice único parcial gestionado
por migración; definir tratamiento de NULL y de registros archivados.

<!-- odoo-example: {"versions": [15, 16, 17, 18], "level": "source-reviewed", "requires": "Dentro de modelo propio; source_key y company_id requeridos."} -->
```python
_sql_constraints = [
    ("source_company_unique", "UNIQUE(source_key, company_id)",
     "The source key must be unique per company."),
]
```

<!-- odoo-example: {"versions": [19], "level": "source-reviewed", "requires": "Dentro de modelo propio; from odoo import models; ambos campos requeridos."} -->
```python
_source_company_unique = models.Constraint(
    "UNIQUE(source_key, company_id)",
    "The source key must be unique per company.",
)
```

`@api.constrains` solo considera campos simples declarados y los disparadores de
create/write; no asegura validación de ausencia de un campo omitido. Distinguir
validación funcional y garantía concurrente en DB. Usar precisión de moneda/UoM,
no dos decimales universales. `@api.ondelete(at_uninstall=False)` permite proteger
borrado sin bloquear desinstalación; True solo con razón explícita.
