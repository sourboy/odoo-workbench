---
name: odoo-frontend-bootstrap
description: Estilos nativos por bundle y versión; auditoría heurística con alcance explícito, diferenciando navegador y PDF.
---

# Estilos por versión

Reusar componentes/clases y tokens presentes en el bundle instalado. Odoo 15 usa
familia Bootstrap 4; 16+ familia 5, pero versión menor/utilidades varían: no asumir
text-bg-* o tokens CSS inventados en todas las ramas. No reimportar Bootstrap/CDN.

Estilos propios prefijados; evitar efectos globales. Inline style/important pueden
ser decisiones justificadas, no fallos de seguridad por sí mismos. En OWL usar
hooks/servicios con cleanup; no prohibir todo JS legacy de Odoo 15 por regex.

El auditor es heurístico: `scripts/audit_bootstrap.py addon --odoo-version 18`.
Sin versión explícita intenta manifest con prefijo de serie; si falta, se detiene.
No presenta salida como validación completa de Odoo. Reportes tienen reglas distintas.

- [Bundles](references/assets-bundles-dark-mode.md)
- [Utilidades](references/bootstrap5-cheatsheet.md)
- [Migración](references/bs4-to-bs5-map.md)
- [OWL](references/qweb-owl-patterns.md)
- [PDF](references/pdf-reports.md)
