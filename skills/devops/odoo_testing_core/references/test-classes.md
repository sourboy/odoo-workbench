# Tests por serie

TransactionCase es la base recomendada en 15–19. SavepointCase ya está deprecado
y fusionado con TransactionCase en 15/16, no recomendarlo para acelerar setup.
En 17+ desaparece. odoo.tests reexporta TransactionCase/HttpCase/tagged en todas
las series revisadas. Form existe en common en 15/16, pasa a tests.form en 17;
`from odoo.tests import Form` funciona en ambas por reexportación.

Fixtures explícitas en setUpClass, tests/__init__ importa archivos de test.
No importar tests desde raíz del addon. TransactionCase revierte cambios; nunca
commit para "hacerlos visibles" a un worker real. Concurrencia requiere prueba
con conexiones distintas y estrategia de cleanup controlada.

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Ejemplo de estructura, no regresión suficiente para lógica custom; tests cargados por Odoo."} -->
```python
from odoo.tests import TransactionCase, tagged

@tagged("post_install", "-at_install")
class TestAnalyticsPartner(TransactionCase):
    def test_partner_name_roundtrip(self):
        partner = self.env["res.partner"].create({"name": "Analytics fixture"})
        partner.write({"name": "Renamed fixture"})
        self.assertEqual(partner.name, "Renamed fixture")
```

Seleccionar con --test-tags /addon o /addon:TestClass.test_method. -i en DB nueva,
-u sobre addon instalado. Reportar número de tests y errores de carga, no solo exit.
