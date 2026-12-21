# Índices de campos

15: index=True para B-tree. 16–19: btree, btree_not_null y trigram además de booleano.
El índice parcial btree_not_null excluye NULL; NO añade restricción NOT NULL.
Trigram requiere soporte pg_trgm/configuración DB; no garantiza uso para todo ILIKE.
Many2one no implica automáticamente el índice óptimo; evaluar JOINs y FK inversa.
Un índice tiene coste de escritura y almacenamiento; no indexar cada campo.

<!-- odoo-example: {"versions": [16, 17, 18, 19], "level": "source-reviewed", "requires": "Campos de modelo propio; importar fields; validar disponibilidad pg_trgm y plan de consulta."} -->
```python
external_reference = fields.Char(index="btree_not_null")
search_label = fields.Char(index="trigram")
```
