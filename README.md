# Odoo Workbench

```text
   ▄███▄                 ██
   █◕█◕█       ▄██▄   ▄████  ▄██▄   ▄██▄
  ▄█████▄     █▀  ▀█ █▀  ██ █▀  ▀█ █▀  ▀█    W O R K B E N C H
 ▄▀  █  ▀▄    ▀█▄▄█▀ ▀█▄▄██ ▀█▄▄█▀ ▀█▄▄█▀    Centro de trabajo Odoo
```

**Odoo Workbench** (`odoo-dev-toolkit` · versión **`0.0.1`**) es un centro de trabajo integral para desarrollar, auditar, probar y empaquetar proyectos de **Odoo 15–20.0**.

Un único motor Python puro alimenta cuatro superficies sincronizadas:
- **TUI interactiva (Textual)** — flujo guiado en 6 etapas para desarrolladores y 5 acciones directas para perfiles sin programación.
- **CLI (Typer + Rich)** — comandos `odoo-workbench` (alias `odoo-dev`, `odoo-dev-toolkit`) con salidas `human`, `json`, `compact` y `toon`, y códigos de salida semánticos (`0 OK`, `1 BLOCKED`, `2 USAGE`, `3 ENVIRONMENT`, `4 DENIED`).
- **Panel visual web (Owl 3, solo lectura)** — mapa del ambiente, grafo, seguridad/estilo OCA, pruebas e i18n y estado de entrega en `127.0.0.1` o HTML offline (`0600`).
- **Servidor MCP opcional (`odoo-skills-mcp`)** — **32 herramientas de solo lectura** y **52 guías verificadas (130 documentos)** para Claude, Antigravity, Cursor, Codex, Copilot, Kiro y Zed.

---

## Documentación principal

| Documento | Qué encontrarás |
|---|---|
| **[Casos de uso (`docs/casos-de-uso.md`)](https://github.com/sourboy/odoo-workbench/blob/main/docs/casos-de-uso.md)** | Mapa unificado de los 6 flujos en TUI, CLI, Panel y MCP, perfiles y roles |
| **[Manual de uso (`docs/manual-de-uso.md`)](https://github.com/sourboy/odoo-workbench/blob/main/docs/manual-de-uso.md)** | Recorrido completo paso a paso (disponible offline con `odoo-workbench docs`) |
| **[Arquitectura (`docs/arquitectura.md`)](https://github.com/sourboy/odoo-workbench/blob/main/docs/arquitectura.md)** | Núcleo puro `core/`, contratos `Result`/`Exit`/`Effect`, motor y exportador Multi-stage |
| **[Distribución para equipos (`docs/team-distribution.md`)](https://github.com/sourboy/odoo-workbench/blob/main/docs/team-distribution.md)** | Empaquetado wheel/sdist, instalación con `uv tool`/`pipx` y verificación |
| **[Motor e instalación técnica (`docs/odoo-dev.md`)](https://github.com/sourboy/odoo-workbench/blob/main/docs/odoo-dev.md)** | Uso desde Python, laboratorio Docker y enlace de agentes |

---

## Empezar desde la terminal

Requisitos: **Python 3.10+** (o **`uv`**). No necesitas clonar el repositorio para usarlo.

### Instalación en 1 solo comando

```bash
# Opción 1 · Recomendada (uv tool — aislada, rápida y actualizable)
uv tool install git+https://github.com/sourboy/odoo-workbench.git

# Con servidor MCP + laboratorio Docker incluidos:
uv tool install "odoo-dev-toolkit[mcp,lab] @ git+https://github.com/sourboy/odoo-workbench.git"

# Opción 2 · Con pipx
pipx install git+https://github.com/sourboy/odoo-workbench.git

# Opción 3 · Script directo estilo Laravel (macOS / Linux — funciona aunque no tengas uv ni pipx)
curl -fsSL https://raw.githubusercontent.com/sourboy/odoo-workbench/main/scripts/install.sh | bash
# Con MCP + Docker + enlace automático a agentes IA:
curl -fsSL https://raw.githubusercontent.com/sourboy/odoo-workbench/main/scripts/install.sh | bash -s -- --full --link-agents

# Opción 4 · Windows PowerShell (1 comando)
irm https://raw.githubusercontent.com/sourboy/odoo-workbench/main/scripts/install.ps1 | iex
```

*(Si el repositorio es privado, añade `--ssh` al script o usa `git+ssh://git@github.com/sourboy/odoo-workbench.git`. Para desarrollo editable local, usa `uv sync --locked --extra mcp --extra lab && bash scripts/link-agents.sh`. Al publicar `0.1.0` en PyPI y Homebrew Tap también funcionarán `uv tool install odoo-dev-toolkit` y `brew install sourboy/tap/odoo-workbench`.)*

Comprueba tu instalación y abre el escritorio:

```bash
odoo-workbench --version
odoo-workbench doctor
odoo-workbench
```

---

## La interfaz interactiva (TUI)

Abre **`odoo-workbench`** (o `odoo-workbench tui`) en cualquier terminal interactiva:

- **Perfiles técnicos (`Junior`, `Semisenior`, `Senior`) — 6 etapas limpias donde cada paso encadena al siguiente:**
  1. **Proyecto** — estado integral del proyecto + entorno local (Docker/PG), panel visual o cambiar de proyecto.
  2. **Construir** — crear módulo guiado, diseñar/revisar sitio web *(+ grafo de dependencias en Senior)*.
  3. **Revisar** — revisión integral en 1 paso (`check`: código + XML + seguridad + estilo), revisión rápida incremental *(+ comparar versiones en Semi/Senior)*.
  4. **Probar** — estado de pruebas en 5 niveles o ejecución en Odoo dentro de Docker desechable.
  5. **Entregar** — análisis de riesgos de entrega y exportación de paquete de producción (`.tar.gz + .env`).
  6. **Asistente** — asistente local con guías verificadas, manual rápido e historial.
- **Perfil `Sin programación` — 5 acciones directas sin submenús:**
  1. `Estado del proyecto` · 2. `Pedir mejora o diseño web` · 3. `¿Está listo para entregar?` · 4. `Abrir panel visual` · 5. `Preguntar al asistente`
- **Atajos rápidos siempre visibles:** `Ctrl+N` (o `n` + Enter) siguiente paso · `Ctrl+P` proyecto · `Ctrl+L` nivel · `Ctrl+T` tema · `/` buscar cualquier acción (`/exportar`, `/fuentes`, `/historial`) · `Esc` volver · `Ctrl+Q` salir.

*(Para el menú clásico de texto usa `odoo-workbench menu` o `ODOO_WORKBENCH_UI=classic`.)*

---

## Los 6 flujos en la CLI

### 1. Proyecto y entorno local (Windows, macOS y Linux)

```bash
# Proyecto directo endurecido con Docker Compose (recomendado)
odoo-workbench workspace init mi_tienda -v 19 --docker --preview
odoo-workbench workspace init mi_tienda -v 19 --docker

# O Hub multi-proyecto con catálogo compartido (Enterprise / shared / OCA)
odoo-workbench workspace hub init ~/Odoo
odoo-workbench workspace list

# Guardar serie y flujo en un repositorio existente
odoo-workbench init . -v 19 --workflow auto

# Abrir el panel visual web (solo lectura en 127.0.0.1)
odoo-workbench panel . --serve --open
```

### 2. Planificar, diseñar y construir

```bash
odoo-workbench plan "Reporte de cobranza con millones de asientos" -v 19 --format compact
odoo-workbench reuse "facturas vencidas" -v 19
odoo-workbench ux "landing del sitio web para ventas" -v 19
odoo-workbench new mi_modulo                 # autodetecta versión y addons/custom en workspaces
```

### 3. Revisar calidad, seguridad e impacto

```bash
# Revisión unificada (manifiestos, XML, seguridad, estilo OCA e impacto opcional)
odoo-workbench check .
odoo-workbench check . --since HEAD --strict --format json

# Comandos granulares para CI/CD y auditoría profunda
odoo-workbench review ./addons -v 19 --strict
odoo-workbench security ./addons -v 19 --strict
odoo-workbench style ./addons -v 19 --strict
odoo-workbench impact ./addons -v 19 --base HEAD
odoo-workbench verify -v 19 --addon account --model account.move --method action_post
```

### 4. Probar en Odoo real (Docker aislado) y mantener

```bash
odoo-workbench test ./addons/custom/mi_modulo -v 19          # vista previa segura
odoo-workbench test ./addons/custom/mi_modulo -v 19 --run    # instala, actualiza y corre tests en Docker
odoo-workbench maintain upgrade .                            # detecta módulos modificados para -u
odoo-workbench maintain i18n ./addons --lang es              # audita archivos .po
odoo-workbench probe check --profile dev19                   # inspecciona instancia viva en solo lectura
```

### 5. Empaquetar y entregar a producción (`ship` / `stack export`)

Exporta un **comprimido `.tar.gz` compacto + `.env.production.example`** listo para desempaquetar en servidor, con **Dockerfile Multi-stage endurecido** (`USER odoo`, addons inmutables en `/opt/odoo-addons`, `tmpfs` `noexec`, `admin_passwd` hasheado en PBKDF2-SHA512 en runtime, cero secretos en capas), dimensionamiento automático de `odoo.conf` y PostgreSQL 17, y **auto-upgrade inteligente dentro del contenedor** (SHA-256 por módulo + `pg_advisory_lock` que ejecuta `odoo -u` solo en módulos modificados tras cada redeploy sin depender de Git ni de subir versión en `__manifest__.py`):

```bash
# Vista previa segura (no escribe nada)
odoo-workbench ship .

# Exportar paquete real con asistente interactivo o flags explícitos
odoo-workbench ship . --apply
odoo-workbench stack export . --profile docker --cpus 4 --ram-gb 8 --with-ci --with-k8s
odoo-workbench stack export . --profile cloud --cpus 4 --ram-gb 8 --pg-ram-gb 8
odoo-workbench stack export . --profile bigdata --cpus 8 --ram-gb 16 --pg-ram-gb 16
```

Perfiles incluidos: **`docker`** (Odoo + PostgreSQL privado), **`cloud`** (PostgreSQL gestionado/separado con TLS `require`) y **`bigdata`** (PostgreSQL de alto volumen sin forzar ClickHouse). Todos los límites y parámetros viven en `.env.production` para reajustar con `./deploy.sh redeploy` sin reconstruir la imagen.

### 6. Asistente, guías y conocimiento offline

```bash
odoo-workbench docs                          # manual offline por capítulos
odoo-workbench search "campos calculados" -v 19
odoo-workbench ask "¿Cómo heredar una vista lista en Odoo 19?" -v 19   # Ollama local opcional
odoo-workbench debug "OOM al actualizar módulo contable" -v 19
odoo-workbench learn status                  # reglas verificadas desde Obsidian local (opcional)
```

---

## Available MCP Tools

El servidor opcional `odoo-skills-mcp` expone **32 herramientas de solo lectura** (`readOnlyHint=True`, `openWorldHint=False`) — ninguna puede escribir archivos, tocar bases ni desplegar:

- **Planificación y arquitectura:** `get_development_blueprint`, `get_workflow`, `find_existing_addons`, `get_addon_template`, `get_infrastructure_baseline`, `get_bigdata_decision`, `get_anti_patterns`
- **Revisión, seguridad y riesgo:** `odoo_check`, `inspect_project`, `review_project`, `validate_addon`, `get_change_impact`, `review_odoo_change`, `verify_odoo_api`, `get_module_risk`, `check_odoo_workspace`
- **Catálogo, diagnóstico y versiones:** `list_skills`, `read_skill`, `read_skill_reference`, `list_skill_references`, `search_skills`, `find_skill_for_task`, `get_skill_section`, `get_skill_status`, `get_odoo_rules`, `get_code_examples`, `check_version_compatibility`, `get_audit_checklist`, `detect_odoo_version`, `get_debugging_plan`, `list_odoo_sources`, `get_case_template`

### Client configuration examples

Ejecuta el asistente automático para generar la configuración de tu editor:

```bash
odoo-skills-mcp setup all
odoo-workbench install --detected --dry-run
odoo-workbench install --detected --yes
```

Para configuración manual por `stdio`, registra un servidor llamado `odoo-skills` apuntando a la ruta absoluta devuelta por `command -v odoo-skills-mcp` sin argumentos adicionales.

---

## Roles, seguridad y privacidad

- **Permisos locales (`ODOO_WORKBENCH_ROLE`):** `reader` (solo lectura), `developer` (predeterminado: crea módulos, pruebas y exportación con confirmación) y `maintainer` (añade sincronización de guías gestionadas). Cambiar el nivel visual en la TUI nunca concede permisos.
- **Privacidad antes de subir a Git:** nunca guardes datos de clientes, secretos ni volcados en el repositorio. Verifica siempre antes de hacer push:

```bash
python3 scripts/privacy.py
.venv-ci/bin/bandit -q --ignore-nosec -r src skills server.py
python -m odoo_dev.validate
PYTHONPATH=tests .venv/bin/python -m unittest discover -s tests
```

## Licencia

Dual: `AGPL-3.0-only OR LicenseRef-Commercial` (ver [LICENSE](https://github.com/sourboy/odoo-workbench/blob/main/LICENSE) y [COMMERCIAL-LICENSE.md](https://github.com/sourboy/odoo-workbench/blob/main/COMMERCIAL-LICENSE.md)).
