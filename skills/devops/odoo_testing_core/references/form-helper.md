# Form

Form simula defaults/onchange y semántica de vista; no navegador. ORM directo para
lógica de negocio; HttpCase/tour para cliente. Import común compatible:

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Dentro de TransactionCase con vista base instalada; probar vista real usada por la funcionalidad."} -->
```python
from odoo.tests import Form

form = Form(self.env["res.partner"])
form.name = "Analytics fixture"
partner = form.save()
self.assertEqual(partner.name, "Analytics fixture")
```

Pruebas de permisos usan usuarios/grupos creados explícitamente; no buscar primer
registro y esperar que exista. with_user controla usuario, with_company no concede
permisos. Expectativa AccessError debe derivar de una ACL/regla real del addon.
