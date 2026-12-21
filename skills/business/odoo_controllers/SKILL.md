---
name: odoo-controllers
description: Endpoints HTTP/JSON-RPC por versión, autenticación y lecturas acotadas sin sudo ni datos públicos por accidente.
---

# Controllers

15–18: type=json para JSON-RPC; 19: type=jsonrpc. type=http es distinto de
JSON-RPC; no confundir un objeto JSON ordinario con su envelope. Declarar methods,
auth y política de CSRF según protocolo; no desactivar CSRF sin analizar el endpoint.
CORS no autoriza. No aceptar nombres de modelo, campos o dominios arbitrarios.

<!-- odoo-example: {"versions": [15, 16, 17, 18], "level": "source-reviewed", "requires": "Lectura autenticada acotada; paginación adicional si se requiere exportar todo."} -->
```python
from odoo import http
from odoo.http import request

class AnalyticsController(http.Controller):
    @http.route("/analytics/contacts", type="json", auth="user", methods=["POST"])
    def contacts(self):
        return request.env["res.partner"].search_read(
            [("is_company", "=", True)], ["name"], limit=80, order="id",
        )
```

<!-- odoo-example: {"versions": [19], "level": "source-reviewed", "requires": "Lectura autenticada; reglas ORM del usuario, sin sudo."} -->
```python
from odoo import http
from odoo.http import request

class AnalyticsController(http.Controller):
    @http.route("/analytics/contacts", type="jsonrpc", auth="user", methods=["POST"])
    def contacts(self):
        return request.env["res.partner"].search_read(
            [("is_company", "=", True)], ["name"], limit=80, order="id",
        )
```

Al extender ruta redecorar con @http.route() y verificar firma real; no copiar la
firma de shop de otra serie. No usar auth=public para listados empresariales por
defecto. Para importación/reportes largos devolver solicitud y ejecutar en jobs.
