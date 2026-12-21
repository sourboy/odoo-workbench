---
name: odoo-orm-api
description: CRUD y agregaciones Odoo por versión, preservando ACL, reglas, prefetch y límites de memoria.
---

# ORM por serie

Verifica el método con `odoo-dev verify --model MODELO --addon ADDON --method METODO -v 19` en la
rama seleccionada. Reproduce el contrato sobre cero, uno o varios registros según la API real.
Comprueba efectos y valor devuelto desde un consumidor antes de proponer una extensión.

Operaciones ordinarias con create(vals_list), write y acciones nativas. No asignar
state para simular confirmación/facturación. search retorna recordset; browse no
valida permisos. Mantener dominios, campos limitados y paginación para cargas grandes.
filtered/mapped operan sobre registros cargados: no reemplazan agregación SQL.

## Agrupación de contactos por país

<!-- odoo-example: {"versions": [15, 16], "level": "source-reviewed", "requires": "Dentro de método; cuenta contactos visibles, no total global."} -->
```python
rows = self.env["res.partner"].read_group(
    [("is_company", "=", True)], ["country_id"], ["country_id"], lazy=True,
)
counts = {row["country_id"][0] if row["country_id"] else False:
          row["country_id_count"] for row in rows}
```

<!-- odoo-example: {"versions": [17, 18, 19, 20], "level": "source-reviewed", "requires": "API _read_group de 17–20.0; resultado por tuplas, Many2one como recordset."} -->
```python
rows = self.env["res.partner"]._read_group(
    [("is_company", "=", True)], ["country_id"], ["__count"],
)
counts = {country.id if country else False: count for country, count in rows}
```

No portar la firma _read_group de 17 a 16. El read_group público devuelve
diccionarios hasta 19 y está deprecado en esa serie. En 20.0 cambia a tuplas
y devuelve IDs en las agrupaciones relacionales. En endpoints públicos no permitir que el cliente invoque métodos privados:
crear una acción pública acotada con autorización explícita.


## Odoo 20.0, lectura pública agrupada

<!-- odoo-example: {"versions":[20],"level":"source-reviewed","requires":"La firma pública de 20.0 devuelve tuplas. Usar dentro de código Odoo y conservar permisos del usuario."} -->
```python
rows = self.env["res.partner"].read_group(
    [("is_company", "=", True)], ["country_id"], ["__count"],
)
counts = {country_id or False: count for country_id, count in rows}
```
