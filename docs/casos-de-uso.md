# Casos de uso — Odoo Workbench

> **Versión actual:** `0.0.1` *(en consolidación hacia `0.1.0`)*  
> Este documento consolida todos los casos de uso reales de **Odoo Workbench** en **6 flujos de trabajo** coherentes entre la **TUI**, la **CLI**, el **Panel Web** y el **servidor MCP**.

---

## 1. Mapa maestro de los 6 flujos

| # | Flujo | Objetivo del usuario | TUI (`odoo-workbench`) | CLI principal (`odoo-workbench ...`) | Panel Web / MCP |
|---|---|---|---|---|---|
| **1** | **Proyecto** | Preparar, abrir o diagnosticar un proyecto y su entorno local | `1 Proyecto` (`Estado y entorno`, `Panel visual`, `Cambiar proyecto`) · `Ctrl+P` | `workspace init/list/check`, `init . -v 19`, `inspect`, `panel . --serve` | Panel Owl 3 (solo lectura) · `check_odoo_workspace`, `inspect_project` |
| **2** | **Construir** | Planificar antes de programar, crear módulos guiados y diseñar vistas o sitios web | `2 Construir` (`Crear módulo`, `Sitio web`, Senior: `Grafo`) | `plan`, `reuse`, `ux`, `new <modulo>`, `graph build` | `get_development_blueprint`, `find_existing_addons`, `get_addon_template` |
| **3** | **Revisar** | Validar calidad, XML, seguridad, estilo OCA e impacto en un solo paso | `3 Revisar` (`Revisión integral`, `Revisión rápida`, Semi/Senior: `Comparar versiones`) | `check .` *(unificado)* · Avanzados: `review`, `security`, `style`, `impact`, `verify`, `risk` | Panel pestañas Seguridad/Grafo · `odoo_check`, `review_project`, `get_change_impact`, `verify_odoo_api` |
| **4** | **Probar** | Ver el estado real de pruebas (5 niveles) y ejecutarlas en Odoo dentro de Docker | `4 Probar` (`Estado de pruebas`, `Ejecutar en Odoo (Docker)`) | `test <modulo> --run`, `maintain upgrade/i18n/snapshot` | Panel pestaña Tests/i18n *(nunca ejecuta Docker desde MCP)* |
| **5** | **Entregar** | Evaluar riesgos de entrega y exportar el paquete de producción reproducible | `5 Entregar` (`Analizar entrega y riesgos`, `Exportar paquete de producción`) | `ship . [--apply]`, `stack export`, `preflight`, `analyze`, `gate`, `audit-compose` | Panel pestaña Entrega · `review_odoo_change`, `get_module_risk` *(MCP nunca empaqueta ni despliega)* |
| **6** | **Asistente** | Consultar dudas, guías verificadas, diagnóstico, casos y manual offline | `6 Asistente` (`Asistente y guías`, `Manual rápido`, `Historial`) | `ask`, `search`, `read`, `debug`, `docs`, `wiki`, `learn` | `search_skills`, `read_skill`, `get_debugging_plan`, `get_case_template` |

---

## 2. Experiencia por perfil vs. permisos reales

Odoo Workbench separa estrictamente **cómo se presenta la interfaz** (*perfil*) de **qué acciones de escritura están autorizadas** (*rol*):

### Perfiles de experiencia (`Ctrl+L` en TUI)

| Perfil | Cómo ve la TUI | Qué casos de uso prioriza |
|---|---|---|
| **Sin programación** | **5 acciones directas** en portada, sin submenús ni jerga técnica | Estado del proyecto · Pedir mejora o diseño web · ¿Está listo para entregar? · Abrir panel visual ejecutivo (`/#resumen`) · Preguntar al asistente |
| **Junior** | **6 etapas** con explicaciones guiadas y confirmación antes de crear | Crear módulo guiado · Revisión integral (`check`) · Probar en Docker · Exportar producción · Manual y asistente |
| **Semisenior** | **6 etapas** + comparación entre versiones | Todo lo anterior + `Comparar contra versión anterior` (`impact`) + inspección en vivo (`probe`) |
| **Senior** | **6 etapas** completas | Todo lo anterior + `Grafo de dependencias` + `verify` contra fuentes Odoo + `gate` / `audit-compose` / `stack` |

### Roles de permisos (`ODOO_WORKBENCH_ROLE`)

| Rol | Lectura / Diagnóstico (`Effect.READ`) | Crear módulos y pruebas Docker (`Effect.WRITE`) | Exportar producción (`Effect.RELEASE`) | Sincronizar guías/recetas (`update`) |
|---|---|---|---|---|
| `reader` | Permitido | Bloqueado (`Exit 4`) | Bloqueado (`Exit 4`) | Bloqueado (`Exit 4`) |
| `developer` *(por defecto)* | Permitido | Permitido con confirmación | Permitido con vista previa + confirmación | Bloqueado (`Exit 4`) |
| `maintainer` | Permitido | Permitido con confirmación | Permitido con vista previa + confirmación | Permitido con confirmación |

---

## 3. Comandos diarios vs. comandos expertos

Para evitar sobrecarga cognitiva, la CLI distingue un **flujo diario de 7 comandos** y conserva los comandos especializados para auditoría avanzada y CI/CD:

| Capa | Comandos | Cuándo usarlos |
|---|---|---|
| **Interfaz interactiva** | `odoo-workbench` (`tui`), `odoo-workbench panel . --serve` | Trabajo diario guiado desde terminal o navegador local |
| **Flujo diario CLI** | `workspace`, `new` *(alias de `scaffold`)*, `plan`, `check`, `test`, `ship` *(o `stack export`)*, `ask` | 90 % del desarrollo diario y pipelines rápidos |
| **Auditoría y CI/CD expertos** | `review`, `security`, `style`, `validate-addon`, `impact`, `verify`, `risk`, `preflight`, `analyze`, `gate`, `audit-compose`, `graph` | Pipelines estrictos, diagnósticos granulares y migraciones entre series |
| **Operaciones e instancia viva** | `probe` *(solo lectura XML-RPC / JSON-2)*, `stack` *(init/lock/check/dockerfile/export)*, `maintain` *(upgrade/i18n/snapshot)* | Inspección de instancias vivas, congelado de repos y mantenimiento |
| **Conocimiento y configuración** | `docs`, `search`, `read`, `debug`, `ux`, `reuse`, `design`, `wiki`, `learn`, `sources`, `setup`, `install`, `update`, `doctor` | Consulta offline, aprendizaje local con Obsidian e instalación en editores IA |

---

## 4. Hallazgos de la auditoría `0.0.1` (pendientes hacia `0.1.0`)

Esta auditoría detectó tres oportunidades concretas para cerrar antes de publicar `0.1.0`:

1. **Migrar los comandos restantes al núcleo único `src/odoo_dev/core/`:** hoy `check` y `ship` ya nacen en `core/ops_daily.py` y se proyectan a CLI y MCP; los demás comandos siguen en `cli/commands/*.py` y `api.py`.
2. **Alinear el nombre del programa en mensajes de ayuda:** `cli/app.py` aún muestra `prog_name="odoo-dev"` en algunos textos de error/ayuda; conviene unificar la identidad en `odoo-workbench` conservando `odoo-dev` como alias.
3. **Reducir superposición en `api.py` (32 herramientas MCP):** varias herramientas granulares se solapan parcialmente con `odoo_check` y `review_odoo_change`; para `0.1.0` se mantendrán compatibles pero agrupadas claramente en la guía para agentes.
