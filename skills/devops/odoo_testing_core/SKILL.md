---
name: odoo-testing-core
description: Seleccionar y ejecutar pruebas Odoo por serie para lógica, seguridad, onchanges, interfaz y rendimiento, con fixtures deterministas.
---

# Odoo Testing Core

Translate each relevant `acceptance_cases` entry from `odoo-dev analyze` into one failing test and
a healthy control. Exercise a public operation as the intended user. Run installation and update
separately. Test discovery and a successful update of the same revision do not demonstrate a
migration from the previous release.

Consultar solo las referencias necesarias. Los ejemplos declaran series y requisitos;
revisión de fuente no equivale a ejecución en una base Odoo.

- [TDD, escribir una prueba antes del cambio](references/tdd.md)
- [Seleccionar pruebas de módulos y reportes afectados](../../business/odoo_module_interaction/references/change-impact.md)
- [Qué demuestra el test](references/anti-patterns.md)
- [Aserciones y medición](references/assertions.md)
- [Form](references/form-helper.md)
- [Mocks y tours](references/mocking.md)
- [Tests por serie](references/test-classes.md)

Para fallos o rendimiento inesperado consultar devops/odoo_debugging.
