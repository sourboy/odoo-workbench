---
name: odoo-best-practices
description: Convenciones y decisiones de desarrollo Odoo/OCA sin reglas de estilo inventadas ni overrides vacíos.
---

# Buenas prácticas

Seguir convenciones de la rama del proyecto: nombres de modelos con puntos,
campos relaciones _id/_ids, XML IDs estables, imports relativos propios y depends
explícitos. Distinguir una convención OCA de una restricción técnica del framework.

- Extender con _inherit; no re-declarar modelos core como nuevos.
- Defaults: constantes o callables adecuados; fields.Date.today sin llamarlo al
  cargar clase es válido. No exigir lambda para cada constante.
- Métodos compute/search/inverse por nombre para permitir extensión.
- API de creación multi en overrides necesarios; no boilerplate create/write vacío.
- Preservar acciones de negocio: write(state) no equivale a action_cancel/confirm.
- ensure_one solo si semántica individual; no romper operaciones multi-record.
- Errores concretos; no except-pass. Savepoint no sustituye por sí solo commit.
- Contexto dict vs kwargs tiene semántica distinta, no prohibición genérica.
- Un search sin limit puede ser válido en conjunto acotado; para grandes volúmenes
  diseñar paginación completa, no truncar silenciosamente con limit=1000.
- Índices por evidencia, no todos los campos. No quitar depends para acelerar.
- _() en mensajes runtime, no envolver string/help/selection estática ni _description.
- No usar attrs en 17+, tree en 18+ o API de otra serie. Leer matriz de versión.

Pylint IDs y hooks se comprueban con la versión instalada; no mantener una lista
inventada de códigos W79xx. Fuentes y verificación en core/odoo_linting_cicd.
Pruebas funcionales, permisos, multiempresa y upgrade según riesgo de la modificación.
