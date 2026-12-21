---
name: odoo-translation
description: Traducción Odoo por serie: extracción de mensajes, PO, campos traducibles y zona horaria.
---

# i18n

Mensajes runtime: _() con literal y parámetros después de extracción. Labels
string/help, selection estática y _description se extraen automáticamente; no
traducir al cargar clase. No usar models.UserError ni account.invoice obsoleto.

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Dentro de validación funcional; record autorizado y mensaje apropiado al usuario."} -->
```python
from odoo import _
from odoo.exceptions import UserError

raise UserError(_("Cannot process record %s.", record.display_name))
```

15 guarda traducciones de campos en ir.translation; desde 16 los campos traducibles
usan JSONB y las traducciones de código usan archivos/caché. No consultar
ir.translation ni inventar company_id allí para soportar todas las series.
Leer campo con with_context(lang=...), usar herramientas de export/import del
servidor exacto y revisar --help: no inventar flags -f o _upsert_lang.

Datetime de Odoo es UTC naive. Para mostrar en zona del usuario usar
fields.Datetime.context_timestamp(record, timestamp); Date no tiene zona horaria.
No llamar astimezone sobre naive asumiendo que es UTC. Para números/fechas utilizar
formatters de serie con argumentos nombrados para idioma si se necesita.

PO conserva referencias y placeholders. Probar español, idioma base y plurales
reales; no prohibir plurales o caracteres especiales. No instalar localizaciones
contables para resolver traducción ni cambiar plan contable como paso genérico.
