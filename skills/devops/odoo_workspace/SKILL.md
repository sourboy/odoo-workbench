---
name: odoo-workspace
description: Organizar el entorno de desarrollo local de Odoo 17, 18 y 19. Para el primer proyecto, varias versiones, rutas de addons, Enterprise, OCA y PostgreSQL por cliente.
---

# Trabajar con varios proyectos

1. Averigua la serie del servidor y si el equipo ya tiene un entorno funcional. Conserva sus decisiones de Docker, editor y repositorios. Usa `odoo-dev workspace list` y `odoo-dev sources` localmente.
2. Para alguien que empieza (en Windows, macOS o Linux), ofrece `odoo-dev workspace` y el [manual del primer proyecto](references/primer-proyecto.md). Conviven **ambas formas de organizar el trabajo**:
   - **Proyecto directo / independiente:** entra en una carpeta vacía y ejecuta `odoo-dev workspace init . -v 18 --docker --preview --json` (o pasa un nombre para crear en `~/OdooProjects`, o `--no-hub`).
   - **Hub multi-proyecto de Arquitecto (`odoo-dev workspace hub`):** para equipos o arquitectos con varios clientes y versiones, `odoo-dev workspace hub init ~/Odoo --preview --json` estandariza `core/`, `enterprise/<serie>/`, `catalog/shared-addons/<serie>/`, `catalog/oca/<serie>/`, `knowledge/cases/` y `projects/`, permitiendo reutilizar recursos en solo lectura con `--with-enterprise`, `--with-shared` y `--use-oca REPO`.
   En ambos modos, al terminar la generación se entrega automáticamente `AMBIENTE.md` (el mapa local vivo de cómo quedó repartido todo su ambiente completo o su mono-ambiente, actualizado con `workspace refresh .` e ignorado por Git) junto con `AGENTS.md`, `.odoo-dev-project.json` y `docs/` (`context.md`, `architecture.md`, `requirements.md`) para orientar a cualquier IA sin mezclar clientes. La creación solo procede si se pidió preparar ese entorno.
3. Comprueba la fuente exacta. Usa `--community-only` si ese es el objetivo. Con Enterprise separado, indica el directorio que contiene web_enterprise. Verifica la revisión autorizada de cada repositorio aunque el manifiesto solo diga 1.0.
4. En un proyecto generado, `odoo-dev workspace check .` revisa rutas. Explica los cambios antes de `workspace refresh .`. En MCP usa `check_odoo_workspace` para consultar. La prueba de arranque se hace por separado.
5. Antes de entregar usa `odoo-dev preflight . --before RUTA_ANTERIOR --json` o `review_odoo_change`. Declara el alcance de addons propios, las dependencias externas y las pruebas que faltan. Consulta `core/odoo_review_audit` si se solicita una revisión.
6. No descargues Enterprise, importes datos reales, instales addons ni ejecutes código de terceros como parte del inventario. La producción requiere revisión del desarrollador, auditoría del artefacto y evidencia en CI protegido.
