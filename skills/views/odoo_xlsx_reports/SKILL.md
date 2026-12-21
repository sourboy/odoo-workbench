---
name: odoo-xlsx-reports
description: Exportes Excel mediante OCA report_xlsx con alcance por rama, memoria acotada y texto externo seguro.
---

# XLSX

Prueba el archivo generado, además del método que devuelve la acción. Reabre el libro y verifica
tipos, fechas, importes y número de filas frente al control. Mide memoria con dos tamaños,
comprueba cancelación y elimina temporales incluso ante un error intermedio.

La receta siguiente se contrastó con OCA/reporting-engine 18.0. Para otras series,
verificar esa rama y dependencias antes de reutilizar; no afirmar compatibilidad
14+ sin evidencia. Declarar report_xlsx y cargar acción report_type=xlsx cuyo
report_name coincida con el nombre del AbstractModel sin el prefijo report.

<!-- odoo-example: {"versions": [18], "level": "source-reviewed", "requires": "OCA report_xlsx 18.0 y acción ligada a res.partner; conjunto seleccionado acotado y autorizado."} -->
```python
from odoo import models

class ContactNamesXlsx(models.AbstractModel):
    _name = "report.analytics_demo.contact_names_xlsx"
    _inherit = "report.report_xlsx.abstract"
    _description = "Contact Names XLSX"

    def generate_xlsx_report(self, workbook, data, records):
        sheet = workbook.add_worksheet("Contacts")
        sheet.write_string(0, 0, "Name")
        for row, record in enumerate(records, start=1):
            sheet.write_string(row, 0, record.name or "")
```

write_string impide interpretar nombres como fórmulas. Campos externos no deben
pasarse a write sin política de fórmulas/URLs. Si existen fórmulas legítimas,
separarlas de texto de usuario. Verificar límites por hoja, redondeo/moneda y fechas.

El wrapper OCA consultado usa BytesIO para el resultado; constant_memory del writer
NO convierte todo el flujo en streaming ni elimina base64/attachment duplicado.
Para exportes grandes: solicitud persistente, filtro temporal, paginación/partes y
límite de memoria medido. No cargar todos los IDs antes del job. Controlar acceso
al archivo y retención. Tests con openpyxl y motor real; no usar xlrd moderno para
XLSX. Conciliar totales y probar encabezados, texto que comienza por '=' y permisos.
