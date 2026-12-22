# Odoo Workbench (Odoo Dev)

Motor Python para desarrollar y auditar módulos de Odoo 15–20.0. La CLI
`odoo-workbench` (alias `odoo-dev`), el panel visual Owl 3, las skills y el servidor MCP opcional comparten un único motor y las mismas reglas.

[Arquitectura de la versión 1.4.0 y guía para añadir operaciones](docs/arquitectura-1.4.md)

### Explora la consola

Escribe **`odoo-workbench`** o `odoo-dev` en una terminal interactiva. Textual abre el escritorio con teclado y ratón.
Elige Sin programación, Junior, Semisenior o Senior. **Ctrl+G** agrupa las acciones por área. Puedes introducir un número y pulsar Enter, filtrar por nombre
o usar las flechas. Esc vuelve al inicio y Ctrl+Q sale. Con **9** abres el panel local de lectura, **10** cambia
el proyecto, **11** el perfil, **12** abre el manual y **22** cambia el tema. El panel termina al cambiar de proyecto
o salir. El perfil sin programación abre el resumen ejecutivo.

Usa `odoo-workbench tui` para abrir Textual explícitamente. `odoo-workbench menu` mantiene el menú clásico de
sesión, también disponible con `ODOO_WORKBENCH_UI=classic`, `TERM=dumb` o `NO_COLOR`. Las salidas redirigidas
y los comandos directos no abren el escritorio. El análisis de archivos no ejecuta pruebas ni autoriza entregas.

Consulta [el manual de la terminal](docs/manual-de-uso.md#preferencias-acciones-y-acceso) para configurar memoria
local, historial, acceso, monitor, análisis incremental, asistente y extensiones versionadas.

```bash
odoo-dev --help                 # Todos los comandos por área
odoo-dev help analyze           # Argumentos, opciones y ejemplo
odoo-dev help workspace init    # Ayuda de una acción concreta
odoo-dev docs                   # Índice del manual local
odoo-dev docs vistas            # Capítulo de interfaz
odoo-dev docs migraciones       # Diagnóstico, volumen y migraciones
```

### Usar la CLI con tu asistente

```bash
odoo-dev init . -v 19 --workflow auto --dry-run
odoo-dev plan "Reporte contable con ClickHouse" -v 19 --operation report --record-count 1000000 --format compact
odoo-dev scaffold ./mi_modulo -v 19 --dry-run --format human
odoo-dev install --detected --dry-run
odoo-dev update --dry-run
odoo-dev docs ia
```

`odoo-dev init` guarda serie y flujo portátiles en `.odoo-dev-project.json`
(sin rutas locales ni secretos; se ignora con `--no-project` y nunca se aplica a `gate`).
Empieza por `compact` para ver las decisiones, los bloqueos y la consulta sugerida.
`--format toon` expresa el mismo resumen. Para CI o evidencia completa usa
`--json`. `--no-input` omite preguntas y `--dry-run` simula los cambios.
Los ejemplos de simulación dejan intactos los archivos.
Consulta las [mediciones y pruebas](docs/revision-consola.md) o escribe `odoo-dev docs formatos`.


**[Abrir el manual de uso en español](docs/manual-de-uso.md)** · [Usarlo con tu IA](docs/manual-de-uso.md#usar-odoo-dev-con-tu-ia) · [Crear un módulo de prueba](docs/manual-de-uso.md#crear-un-módulo-de-prueba) · [Resolver problemas](docs/manual-de-uso.md#resolver-problemas)

[Revisión por área, mapa y plan de mejora](docs/p0-ingenieria.md) ·
`odoo-dev analyze ./addons -v 19 --before ./anterior` devuelve riesgos,
pruebas pendientes y la skill adecuada para cada acción.

Para revisar un diseño, prueba `odoo-dev plan "Informe de cobranza con millones de asientos" -v 19`.
El campo `challenge` propone qué intentar refutar antes de programar. Tras el cambio,
`preflight` propone pruebas en `acceptance_cases`. Consulta la
[bitácora por versión](docs/manual-de-uso.md#documentar-y-consultar-casos) y el
[plan de ingeniería con IA](docs/plan-ingenieria-ia.md) para ver el flujo completo,
las fuentes comparadas y las pruebas pendientes.

El [piloto P1 de Odoo y ClickHouse](docs/p1-casos-volumen.md) incluye
regresiones de memoria, paginación, bajas lógicas y permisos. Prueba
`odoo-dev debug "Código 62 al paginar en ClickHouse" -v 18 --json` y revisa
`case_checks` para localizar la guía del caso.

El [aprendizaje local desde Obsidian](docs/manual-de-uso.md#aprender-de-obsidian-automáticamente)
es opcional. Una vez configurado, añade controles verificados por serie a la
CLI y al MCP sin copiar notas al repositorio. Consulta `odoo-dev learn status`.

Si ya lo tienes instalado, prueba desde cualquier terminal
`odoo-dev ux "cobranza de facturas" -v 19`. Obtendrás una propuesta de vista,
filtros, widgets y una referencia nativa. Cambia 19 por la serie del proyecto.
La consulta no modifica archivos ni abre la base de datos.

## Antes de compartir cambios

Guarda notas, capturas, datos y configuraciones de clientes fuera de este repositorio.
Comparte únicamente el problema general con una prueba ficticia. Ejecuta
`make privacy` **antes de subir cambios a Git** y revisa el diff que vas a publicar.
Requiere Git, Python 3 y Trivy. Consulta la [guía de privacidad](docs/maintenance.md#separar-los-casos-privados-de-la-biblioteca-pública).

## Empezar desde la terminal

```bash
# Desde la carpeta de Odoo Dev, con Python 3.10 o posterior
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
odoo-dev doctor --json
odoo-dev setup
odoo-dev plan "Reporte contable con ClickHouse" -v 19 --operation report
odoo-dev tools
```

Para revisar código existente, cambia a la carpeta de tu proyecto Odoo y
ejecuta `odoo-dev inspect ./addons`. Ajusta la ruta a tus addons propios.

Para mantener MCP y usar también el laboratorio de pruebas, instalar
`python -m pip install -e '.[mcp,lab]'` o `uv sync --locked --extra mcp --extra lab`.
El paquete distribuible es `odoo-dev-toolkit` y publica los comandos `odoo-workbench`,
`odoo-dev` y `odoo-skills-mcp` por compatibilidad. Consulta la [guía de distribución para equipos](docs/team-distribution.md).
Con el entorno editable en `.venv`, `bash scripts/link-agents.sh` enlaza
los comandos y la skill breve para los asistentes locales compatibles.

La [guía de arquitectura e instalación](docs/odoo-dev.md) cubre Python, CI,
la conexión de asistentes, la revisión de proyectos y el laboratorio Docker.
Para clientes sin MCP se puede consultar `odoo-dev instructions`.

## Tu primer proyecto y la revisión de cada cambio (Windows, macOS y Linux)

Cualquier desarrollador —incluso si empieza desde cero— puede levantar un entorno
local de Odoo 17, 18 o 19 eligiendo la opción que prefiera en **Windows (PowerShell),
macOS o Linux**:

| Modalidad | Cuándo elegirla | Comando |
| :--- | :--- | :--- |
| **Docker Compose (`--docker`)** | **Recomendada para novatos**: entra en una carpeta vacía y arranca sin instalar Python, compiladores C ni PostgreSQL local. Genera `compose.yaml` endurecido (`user: odoo`, `cap_drop: [ALL]`, `read_only: true`, loopback `127.0.0.1`, secretos en `.secrets/` y rol DB sin superusuario). | `odoo-dev workspace init . -v 18 --docker --preview` |
| **Fuentes locales** | Para depurar el código fuente de Odoo línea a línea con `.venv` y PostgreSQL local. | `odoo-dev workspace init . -v 18 --preview` |

También conviven **dos formas de organizar tus proyectos** según tu escala:
- **Proyecto directo (simple):** entra a cualquier carpeta vacía y corre `odoo-dev workspace init . -v 19 --docker` (o pasa un nombre para crearlo en `~/OdooProjects`, o `--no-hub`).
- **Hub multi-proyecto de Arquitecto (`odoo-dev workspace hub`):** si manejas varios clientes, series (17, 18, 19), Enterprise y módulos propios reutilizables, `odoo-dev workspace hub init ~/Odoo` crea un centro estándar (`core/`, `enterprise/<serie>/`, `catalog/shared-addons/<serie>/`, `catalog/oca/<serie>/`, `knowledge/cases/` y `projects/`). Luego cada proyecto puede reutilizar tu catálogo en solo lectura con `--with-enterprise`, `--with-shared` y `--use-oca REPO`.

En ambos modos, al crear las carpetas se genera automáticamente **`AMBIENTE.md`** (la radiografía local de cómo quedó repartido tu ambiente completo o tu mono-ambiente, con árbol de carpetas, URL, BD y `addons_path` activo, actualizada en cada `workspace refresh .`), además de `AGENTS.md`, `.odoo-dev-project.json` y `docs/` (`context.md`, `architecture.md`, `requirements.md`) para que cualquier IA entienda el contexto del cliente sin mezclar proyectos. El [manual del primer proyecto](skills/devops/odoo_workspace/references/primer-proyecto.md)
(o `odoo-dev workspace guide`) explica paso a paso todas las combinaciones para Windows, macOS y Linux.

```bash
# Opción A: entorno local endurecido con Docker (sin clonar Odoo)
odoo-dev workspace init tienda -v 18 --docker --preview
odoo-dev workspace init tienda -v 18 --docker

# Opción B: entorno desde código fuente local
odoo-dev workspace init tienda -v 18 --preview

odoo-dev workspace list
# En la raíz de un proyecto existente con Git, antes de confirmar el cambio
odoo-dev preflight ./addons -v 18 --base HEAD
```

### Seguridad en Docker, CI/CD e ingeniería asistida

- **Seguridad en Docker:** consulta [Seguridad operativa de Linux, Docker y Odoo](skills/devops/odoo_infrastructure/references/deployment-security.md),
  [Despliegue Docker](skills/devops/odoo_infrastructure/references/docker-deployment.md) y el
  [Compose local endurecido](skills/devops/odoo_infrastructure/assets/compose.dev.yaml).
  Antes de staging o producción, audita el Compose renderizado con:
  `docker compose -f compose.yaml -f compose.prod.yaml config --format json | odoo-dev audit-compose --image "$ODOO_IMAGE" --platform linux/amd64`
  (o con el script completo [audit-release.sh](skills/core/odoo_linting_cicd/assets/audit-release.sh) + Trivy).
- **CI/CD listo para adaptar:** consulta la [matriz de compuertas de seguridad](skills/core/odoo_linting_cicd/references/security-gates.md)
  y la [plantilla práctica de pipeline CI/CD](skills/core/odoo_linting_cicd/references/cicd-pipeline.md)
  (GitHub Actions + equivalencias GitLab CI: `validate-addon` → `security --strict` → tests Odoo `-i`/`-u` → `audit-compose` + Trivy → `odoo-dev gate`).
- **Diseño por etapas, grafos, docs y pruebas defensivas:**
  - *Addy Osmani (etapas):* `odoo-dev design "Tu tarea" -v 19` o `odoo-dev plan ... --full`.
  - *Strix (controles defensivos):* `odoo-dev security ./addons -v 19 --strict` (ACL globales, SQL interpolado en `execute()`, `eval`/`exec`/`shell=True`, rutas `auth='none'`/`csrf=False`, `sudo()`, logs sensibles y timeouts HTTP).
  - *Estilo OCA nativo (`odoo-dev style`):* `odoo-dev style ./addons -v 19 --strict` (traducciones dinámicas en `_()`, `default=fields.Datetime.now()` congelados, `except:` desnudo, `print()`, `_description`, `@api.model_create_multi`, `<data>` obsoleto, XPath por `@string`, `position="replace"`, IDs XML duplicados y licencias/duplicados de manifiesto).
  - *Inspección en vivo de solo lectura (`odoo-dev probe`):* perfiles multi-entorno en `0600` (secretos solo por variable de entorno), protocolo dual automático **XML-RPC (15–18)** y **JSON-2 REST (19+)** para consultar versión real, módulos instalados, `fields_get`, arquitectura XML `get_view` (XPath sin adivinar) y `search_read` acotado (`odoo-dev probe profile add dev19 --url http://127.0.0.1:8069 --db demo --token-env ODOO_API_KEY`).
  - *Stack reproducible y Dockerfile endurecido (`odoo-dev stack`):* `odoo-dev stack init . -v 19` → `stack lock .` (fija commits SHA-40 y huellas de manifiestos en `odoo-stack.lock.json`) → `stack check .` (detecta deriva, ramas cruzadas y addons duplicados) → `stack dockerfile .` (genera `Dockerfile` reproducible con `USER odoo`, addons de solo lectura y sin secretos).
  - *Mantenimiento local seguro (`odoo-dev maintain`):* actualización selectiva `-u` solo de módulos cambiados según Git (`maintain upgrade .`), auditoría de traducciones `.po` sin traducir/fuzzy/duplicadas (`maintain i18n ./addons --lang es`) y plan/verificación SHA-256 de respaldos coordinados BD + filestore (`maintain snapshot .` / `--verify`).
  - *Graphify (mapas de dependencias):* `odoo-dev graph build ./addons -v 19 --graphify` y `odoo-dev analyze ... --dashboard informe.html`.
  - *Centro visual de solo lectura (`odoo-dev panel`):* ambiente (Hub, mono-ambiente o carpeta de addons), topología DevOps, grafo, seguridad + estilo OCA, tests e i18n y semáforo de entrega en una página. `odoo-dev panel . --serve` abre un servidor solo-GET en `127.0.0.1` que rechaza otros `Host`; `odoo-dev panel . --export panel.html` deja un HTML offline (`0600`) con CSP que solo ejecuta sus dos scripts por hash SHA-256. Usa un mini-runtime propio con la API de señales de Owl 3, no `@odoo/owl`. Nunca lee el contenido de `.secrets/` ni aprueba la entrega: los tests se cuentan estáticamente y la ejecución queda en `not-run`.
  - *Sitios web y portal con estilo empresarial (`views/odoo_website_design`):* sistema de diseño propio para Odoo 17–19 montado sobre QWeb, Bootstrap y snippets: paleta `o-color-1..5`, valores de botones y radios editables desde el editor web, distribuciones con snippets verificados por serie y `audit_website.py`, un auditor estático de contraste, foco, `alt`, títulos y recursos de terceros. `odoo-dev ux` lo sugiere cuando la tarea habla de sitio web, landing, tema o portal.
  - *Context7 (docs públicas opcionales):* añade `--context7` en `verify` o `analyze` con `CONTEXT7_API_KEY`.
  - *Asistente local opcional con Ollama (`odoo-dev ask`):* para quien usa la terminal sin IDE con IA, `odoo-dev ask "¿Cómo agrego un campo calculado?" -v 19` consulta un modelo local en `127.0.0.1:11434` (solo loopback, sin empaquetar pesos y fundamentado estrictamente en la evidencia de Odoo Dev; admite `--dry-run` sin Ollama).

Si el proyecto lo creó el asistente, basta con `odoo-dev preflight .` desde
su raíz. Añade `--base COMMIT` o `--before RUTA` para ver lo que cambió.
La [revisión para el desarrollador](skills/core/odoo_review_audit/references/revision-de-cambios.md)
distingue hallazgos estáticos, pruebas pendientes y evidencia de producción.
Consulta también las [pruebas de arranque por serie](docs/workspace-verification.md).

## Antes de instalar un módulo

`make install` abre el asistente en una terminal. Con pip o uv directo,
ejecuta `odoo-dev setup` para registrar las fuentes existentes, elegir
un flujo o guardar una variante. Para **Aplicaciones → Activar** hay
un complemento independiente para Odoo 17, 18 y 19. Revisa el
[procedimiento de instalación y aprobación](docs/installation-and-delivery.md)
antes de instalarlo. Por defecto bloquea la activación desde las tres vistas
estándar si falta la aprobación de CI.

```bash
odoo-dev workflow "Migrar reporte contable con ClickHouse"
odoo-dev sources
odoo-dev verify -v 19 --addon account --model account.move --method action_post
odoo-dev risk addons -v 19 --record-count 20000000 --strict
```

## Verificar cambios entre módulos

Desde la raíz común de los addons, `odoo-dev impact . -v 19 --strict`
compara el árbol de trabajo con HEAD. Para una rama ya confirmada indicar
`--base SHA`. Identifica módulos dependientes, referencias a campos,
métodos e identificadores XML y reportes que conviene probar. Con código
de confianza y Docker autorizado, añadir `--run` ejecuta las pruebas de
cada módulo afectado junto con los demás. Consultar la
[guía de impacto, caso reproducible e integración en CI](docs/change-impact.md).

## Flujo recomendado: desarrollo nativo y big data

El adaptador MCP ofrece consultas de lectura. El laboratorio se ejecuta
explícitamente desde la terminal. El objetivo es reutilizar modelos, acciones y vistas nativos, priorizando
extensión declarativa y preservando lógica de negocio. Un override pequeño puede
ser necesario; debe justificarse y respetar el contrato de `super()`.

1. Confirmar serie del servidor (el manifiesto es una pista).
2. `get_development_blueprint("reporte mensual de ventas", "18.0", 5000000, "report")`.
   Incluye candidatos de reutilización. Amplía la búsqueda en Odoo, OCA y la
   comunidad y verifica el ajuste antes de crear el addon.
3. Leer `core/odoo_native_extension` y las skills sugeridas; cargar referencias puntuales.
4. Para ETL/ClickHouse/warehouse: `business/odoo_analytics_pipeline`.
5. Implementar y probar el addon en esa serie; medir antes de optimizar.
6. Guardar lecciones mediante `get_case_template("caso", "18.0")` y el
   [flujo de mantenimiento](docs/maintenance.md).

`find_skill_for_task(task, odoo_version)` acepta versión y reconoce español con
acentos. Descubre nuevas skills por metadatos además del mapa de intenciones.
`check_version_compatibility` responde con JSON: matriz acotada a transiciones verificadas o
`needs_source_verification`. No deduce compatibilidad buscando palabras.
`get_bigdata_decision` elige por operación; `record_count=0` significa desconocido.
No existe un umbral de un millón de filas que obligue a abandonar el ORM.

Validación local (después de instalar):

```bash
make test PYTHON=.venv/bin/python
make validate PYTHON=.venv/bin/python
```

`make inspect` abre el inspector interactivo. Las pruebas automáticas validan
el MCP, el catálogo y decisiones de regresión; no sustituyen pruebas en Odoo.
Los ejemplos heredados aún requieren comprobar APIs en la versión destino.

### Codex

Agregar al archivo de configuración MCP del cliente, ajustando la ruta absoluta:

```toml
[mcp_servers.odoo-skills]
command = "/ruta/odoo-skills/.venv/bin/odoo-skills-mcp"
```

Reiniciar/reconectar el MCP tras cambiar Python. Las skills se leen al consultar;
no se necesita reinstalar en modo editable. Un wheel contiene una copia del catálogo:
para actualizarla hay que reconstruir/reinstalar o configurar un directorio externo.

---

## Optional MCP adapter

### 1. Install (one time)

```bash
cd /path/to/odoo-skills
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[mcp,lab]'
```

Verify:
```bash
which odoo-skills-mcp
# → /path/to/odoo-skills/.venv/bin/odoo-skills-mcp
```

### 2. Get your editor config (auto-generated)

```bash
odoo-skills-mcp setup
```

This prints your **exact paths** in a ready-to-paste JSON for any editor:

```bash
odoo-skills-mcp setup vscode    # VS Code / Copilot
odoo-skills-mcp setup cursor    # Cursor
odoo-skills-mcp setup claude    # Claude Desktop
odoo-skills-mcp setup windsurf  # Windsurf
odoo-skills-mcp setup zed      # Zed
odoo-skills-mcp setup all      # All editors at once
```

Example output:
```
╔══════════════════════════════════════════════════════════╗
║           odoo-skills-mcp — Setup Helper                ║
╚══════════════════════════════════════════════════════════╝

  Binary:     /path/to/odoo-skills/.venv/bin/odoo-skills-mcp
  Skills dir: /path/to/odoo-skills/skills
  OS:         Linux x86_64

────────────────────────────────────────────────────────────
  VS Code / GitHub Copilot
  File: .vscode/mcp.json (in your project root)
────────────────────────────────────────────────────────────
{
  "servers": {
    "odoo-skills": {
      "type": "stdio",
      "command": "/path/to/odoo-skills/.venv/bin/odoo-skills-mcp",
      "env": {
        "ODOO_SKILLS_DIR": "/path/to/odoo-skills/skills"
      }
    }
  }
}
```

Merge only the `odoo-skills` entry into the indicated configuration file.
Keep other servers, permissions and settings. Reload the connection and
verify the tools exposed to the current session.

### 3. Reload the editor

- **VS Code**: `Cmd+Shift+P` → "Reload Window"
- **Cursor**: `Cmd+Shift+P` → "Reload Window"
- The MCP tools appear automatically in Agent/Chat mode.

---

## Reinstall After Making Changes

### Changed SKILL.md files only?

**Editable checkout:** no reinstall needed; skills are read on each call. For a wheel install, rebuild/reinstall or use `ODOO_SKILLS_DIR`.

### Changed `server.py` or `pyproject.toml`?

```bash
cd /path/to/odoo-skills
source .venv/bin/activate
pip install -e '.[mcp,lab]'
```

Then reload the editor.

---

## Client Configuration Examples

### VS Code / GitHub Copilot

`.vscode/mcp.json` in your project root:
```json
{
  "servers": {
    "odoo-skills": {
      "type": "stdio",
      "command": "/path/to/odoo-skills/.venv/bin/odoo-skills-mcp",
      "env": {
        "ODOO_SKILLS_DIR": "/path/to/odoo-skills/skills"
      }
    }
  }
}
```

Or global in `settings.json`:
```json
{
  "mcp": {
    "servers": {
      "odoo-skills": {
        "type": "stdio",
        "command": "/path/to/odoo-skills/.venv/bin/odoo-skills-mcp",
        "env": {
          "ODOO_SKILLS_DIR": "/path/to/odoo-skills/skills"
        }
      }
    }
  }
}
```

### Claude Desktop

`~/Library/Application Support/Claude/claude_desktop_config.json` (macOS):
```json
{
  "mcpServers": {
    "odoo-skills": {
      "command": "/path/to/odoo-skills/.venv/bin/odoo-skills-mcp",
      "env": {
        "ODOO_SKILLS_DIR": "/path/to/odoo-skills/skills"
      }
    }
  }
}
```

### Cursor

`.cursor/mcp.json` (project) or `~/.cursor/mcp.json` (global):
```json
{
  "mcpServers": {
    "odoo-skills": {
      "command": "/path/to/odoo-skills/.venv/bin/odoo-skills-mcp",
      "env": {
        "ODOO_SKILLS_DIR": "/path/to/odoo-skills/skills"
      }
    }
  }
}
```

### Windsurf

`~/.codeium/windsurf/mcp_config.json`:
```json
{
  "mcpServers": {
    "odoo-skills": {
      "command": "/path/to/odoo-skills/.venv/bin/odoo-skills-mcp",
      "env": {
        "ODOO_SKILLS_DIR": "/path/to/odoo-skills/skills"
      }
    }
  }
}
```

### Zed

`.zed/settings.json` (project) or `~/.config/zed/settings.json` (global):
```json
{
  "context_servers": {
    "odoo-skills": {
      "command": {
        "path": "/path/to/odoo-skills/.venv/bin/odoo-skills-mcp",
        "args": [],
        "env": {
          "ODOO_SKILLS_DIR": "/path/to/odoo-skills/skills"
        }
      }
    }
  }
}
```

### CLI — Test without any editor

```bash
# Interactive MCP Inspector (opens in browser)
cd /path/to/odoo-skills
source .venv/bin/activate
mcp dev server.py

# Run server directly (stdio)
odoo-skills-mcp
```

---

## Environment Variables

| Variable | Purpose | Default |
| :--- | :--- | :--- |
| `ODOO_SKILLS_DIR` | Primary skills directory (overrides bundled) | Auto-detect from repo or package |
| `ODOO_SKILLS_EXTRA_DIRS` | Extra skill roots, `:`-separated | Empty |

Priority: `ODOO_SKILLS_DIR` → `ODOO_SKILLS_EXTRA_DIRS` → local source `skills/` → bundled package.

---

## Available MCP Tools

**Discovery workflow:** `find_skill_for_task` → `search_skills` → `list_skills` → `read_skill`
**Code workflow:** `get_code_examples` or `get_skill_section` instead of `read_skill` (saves tokens)
**Review workflow:** `get_audit_checklist` + `get_odoo_rules` before touching existing code

| Tool | Input | What it does |
| :--- | :--- | :--- |
| `find_skill_for_task` | Natural language (ES/EN) | Returns matches via intent map + metadata; optional target version |
| `search_skills` | Keyword or method | Full-text search with context snippets |
| `list_skills` | *(none)* | Browse all skills as a table |
| `read_skill` | Path e.g. `"models/odoo_fields"` | Returns full SKILL.md content |
| `get_skill_section` | Path + headline text | Reads only a named section from a skill |
| `get_code_examples` | Path + required `odoo_version` + optional concept | Returns only version-scoped examples with current source review; not runtime-tested |
| `get_skill_status` | Skill path | Review integrity, sources and runtime-validation limits |
| `get_odoo_rules` | Optional topic keyword | Non-negotiable OCA rules from all skills |
| `get_audit_checklist` | Optional area (e.g. "security") | All review/checklist sections for an area |
| `check_version_compatibility` | Feature + version(s) | Compatibility notes for a feature across versions |
| `detect_odoo_version` | manifest_path | Reads a checkout or a manifest version hint. Confirm the running server separately |
| `get_bigdata_decision` | record_count + operation | Recommends approach by operation and measurement; volume is context |
| `get_anti_patterns` | Optional area filter | Extracts anti-patterns and prohibited patterns from skills |
| `read_skill_reference` | Skill path + filename | Reads a specific reference guide from references/ |
| `list_skill_references` | Skill path | Lists all reference files in a skill's references/ |
| `get_development_blueprint` | Task, version, operation, optional view_type, widget, field_type, include_stages, choice and steps | Design, reuse, native UX and evidence by stage |
| `find_existing_addons` | Task + version | Versioned candidates from the configured catalog |
| `get_debugging_plan` | Symptom + version | Diagnostic path and evidence |
| `get_infrastructure_baseline` | Resource inputs | PostgreSQL and Odoo sizing candidate |
| `get_case_template` | Title + version | Draft case record for later review |
| `get_addon_template` | Version + name + optional filename | Scaffold inventory or one file |
| `validate_addon` | Addon directory + version | Read-only static findings |
| `inspect_project` | Project path, full or graph_target with odoo_version and graph_depth | Inventory or reverse dependency map |
| `review_project` | Project path and explicit version | Static audit across addons including Python and ACL checks |
| `get_change_impact` | Current and previous addon directories, series and optional strict flag | Changed contracts, downstream addons, report candidates and test selection |
| `get_workflow` | Task, choice, optional steps | Development flows and recommendation |
| `list_odoo_sources` | Local folder or registered paths | Checked releases and missing sources |
| `check_odoo_workspace` | Project path | Verify local workspace layout and version configuration |
| `review_odoo_change` | Project path, optional baseline, version and include_analysis | Review changes, unresolved APIs, risk, actions by skill and test discovery |
| `verify_odoo_api` | Project or model, source and optional previous series | Definitions, locations and migration differences |
| `get_module_risk` | Project, series, baseline and declared volume | Findings, mitigations and mandatory evidence |

---

## Modular Skills with `references/`

Large skills are split into a lightweight **SKILL.md** (master index, ~30-50 lines) plus detailed **reference guides** in a `references/` subdirectory (~100-200 lines each). This saves tokens: the agent reads only the index first, then loads the specific reference it needs.

### Structure

```
skills/business/odoo_bigdata_patterns/
├── SKILL.md                          # Master index (~35 lines)
└── references/
    ├── decision-matrix.md            # Volume-based approach selection
    ├── anti-patterns.md              # The 10 Big Data Killers
    ├── store-true-trap.md            # store=True risks & alternatives
    ├── batch-processing.md           # Batch patterns & context flags
    ├── raw-sql.md                    # Safe SQL & cache invalidation
    └── escalation-path.md            # When to escalate ORM → SQL → queue_job
```

### How to use

1. `read_skill("business/odoo_bigdata_patterns")` → lightweight index with table of references
2. `list_skill_references("business/odoo_bigdata_patterns")` → all available reference files
3. `read_skill_reference("business/odoo_bigdata_patterns", "anti-patterns.md")` → only that guide

### Skills with references/

| Skill | References | Topics |
| :--- | :--- | :--- |
| `business/odoo_bigdata_patterns` | 6 | decision matrix, anti-patterns, store=True, batch, SQL, escalation |
| `models/odoo_mixins` | 7 | mail.thread, activity, image, portal, alias, custom, anti-patterns |
| `models/odoo_transactions` | 6 | transaction model, savepoints, error handling, cache, locking |
| `models/odoo_sql_views` | 5 | live views, materialized, security, comparison |
| `devops/odoo_testing_core` | 5 | test classes, Form helper, assertions, mocking |
| `devops/odoo_profiling` | 5 | server flags, query counting, tools, postgresql, workflow |
| `models/odoo_indexing_strategy` | 4 | ORM indexes, composite, EXPLAIN, maintenance |

## Golden Rules (Apply to Every Task)

1. **Detect the target Odoo version first** — inspect `__manifest__.py` before loading detailed rules.
2. **Model First → Security → Views** — never create a view without its security defined.
3. **Never modify core Odoo source** — prefer configuration, fields and inherited views; justify method overrides.
4. **No `cr.commit()`** — let the framework manage the transaction.
5. **No hardcoded DB IDs** — always use XML IDs (`env.ref(...)`).
6. **No `print()`** — use `_logger = logging.getLogger(__name__)`.
7. **Small commits** — one commit per feature or fix, with prefix: `[ADD]`, `[FIX]`, `[IMP]`, `[REF]`, `[MIG]`.
8. **Audit output must include a compliance plan** — findings alone are not enough.

---

## Navigation by Intent

### New Module / Application

| Task | Read This Skill |
| :--- | :--- |
| Create a module from scratch, scaffold, manifest, versioning | `skills/core/odoo_new_application/SKILL.md` |
| Understand three-tier architecture, module tree, editions | `skills/core/odoo_architecture/SKILL.md` |
| Large-scale design, anti-patterns, architectural decisions | `skills/business/odoo_architect_engineer/SKILL.md` |
| Break a feature into atomic tasks (TDD, impact analysis) | `skills/core/odoo_task_generation/SKILL.md` |

### Code Standards & Quality

| Task | Read This Skill |
| :--- | :--- |
| OCA naming conventions, import order, forbidden patterns | `skills/core/odoo_best_practices/SKILL.md` |
| Version-specific differences, breaking changes, review baseline | `skills/core/odoo_version_knowledge/SKILL.md` |
| Auditoría de seguridad, CI/CD, instalación y upgrade | `skills/core/odoo_linting_cicd/SKILL.md` |
| Unit tests, `TransactionCase`, `Form`, `freeze_time`, mocking | `skills/devops/odoo_testing_core/SKILL.md` |
| Review existing module, audit security/performance/tests/upgrade readiness | `skills/core/odoo_review_audit/SKILL.md` |
| Convert an audit into a concrete standards roadmap | `skills/core/odoo_standards_compliance_plan/SKILL.md` |

### Data Models & Fields

| Task | Read This Skill |
| :--- | :--- |
| Add fields (Char, Integer, Float, Date, Binary, Html…) | `skills/models/odoo_fields/SKILL.md` |
| Computed fields (`@api.depends`), `store=True`, `@api.onchange` | `skills/models/odoo_fields/SKILL.md` |
| Relational fields (Many2one, One2many, Many2many), `related=` | `skills/models/odoo_model_relations/SKILL.md` |
| SQL constraints, `@api.constrains`, `@api.ondelete` | `skills/models/odoo_constraints/SKILL.md` |
| Model inheritance (`_inherit`, `_inherits`, mixins) | `skills/models/odoo_inheritance/SKILL.md` |
| `sudo()`, `ensure_one()`, access patterns | `skills/models/odoo_model_patterns/SKILL.md` |
| Multi-company fields, `check_company`, company record rules | `skills/models/odoo_multi_company/SKILL.md` |
| `TransientModel`, popup wizard dialogs | `skills/models/odoo_wizards/SKILL.md` |

### ORM & Business Logic

| Task | Read This Skill |
| :--- | :--- |
| CRUD (`create`, `write`, `search`, `unlink`, `read_group`) | `skills/models/odoo_orm_api/SKILL.md` |
| `super()` usage, decorators, core ORM patterns | `skills/core/odoo_core_development/SKILL.md` |
| HTTP controllers, JSON API, website routes, CSRF | `skills/business/odoo_controllers/SKILL.md` |
| Cross-module dependencies, `Command` API, `hooks.py` | `skills/business/odoo_module_interaction/SKILL.md` |
| Batch operations, prefetch, `read_group`, context flags | `skills/business/odoo_performance_patterns/SKILL.md` |
| Decide between ORM and SQL for heavy reporting/data | `skills/business/odoo_sql_vs_orm/SKILL.md` |

### Security

| Task | Read This Skill |
| :--- | :--- |
| ACL CSV (`ir.model.access.csv`), groups, record rules | `skills/business/odoo_security_introduction/SKILL.md` |
| Multi-company security, `company_ids` domain | `skills/models/odoo_multi_company/SKILL.md` |

### Views & UI

| Task | Read This Skill |
| :--- | :--- |
| List, Form, Search, Activity, Calendar views | `skills/views/odoo_views_basic/SKILL.md` |
| XPath inheritance, modifying existing views | `skills/models/odoo_inheritance/SKILL.md` |
| Kanban views, QWeb directives (`t-if`, `t-foreach`) | `skills/views/odoo_qweb_kanban/SKILL.md` |
| Buttons (object/action), server actions, confirm dialogs | `skills/views/odoo_actions_buttons/SKILL.md` |
| Menus, `ir.actions.act_window`, view modes, targets | `skills/views/odoo_ui_navigation/SKILL.md` |
| Stat buttons, widgets, `decoration-*`, handle ordering | `skills/views/odoo_ui_improvements/SKILL.md` |
| QWeb PDF/HTML reports, `ir.actions.report` | `skills/views/odoo_reports/SKILL.md` |
| XLSX / Excel reports, OCA `report_xlsx`, multi-sheet export | `skills/views/odoo_xlsx_reports/SKILL.md` |
| OWL 2.0 components, reactive state, asset bundles | `skills/views/odoo_owl_frontend/SKILL.md` |
| Bootstrap 5/BS4 migration, SCSS standards, `audit_bootstrap.py` | `skills/views/odoo_frontend_bootstrap/SKILL.md` |

### Module Lifecycle

| Task | Read This Skill |
| :--- | :--- |
| Migration scripts (`pre-migration.py`), `openupgradelib` | `skills/devops/odoo_migrations/SKILL.md` |
| `readme/` fragments, `CHANGELOG.rst`, OCA documentation | `skills/core/odoo_new_application/SKILL.md` |
| PostgreSQL tuning, workers, nginx, Docker, deployment | `skills/devops/odoo_infrastructure/SKILL.md` |

---

## Quick Decision Trees

| Question | Answer |
| :--- | :--- |
| Computed field or onchange? | `odoo_fields` → section "Computed vs Onchange" |
| How to prevent record deletion? | `odoo_constraints` → section "@api.ondelete" |
| Can this release deploy? | `get_audit_checklist("ci/cd")` and `security-gates.md` |
| Should I use `position=replace` in XPath? | `odoo_inheritance` → avoid it; use `invisible=` instead |
| How to add a PDF report? | `odoo_reports` |
| How to add an Excel / XLSX report? | `odoo_xlsx_reports` |
| How does multi-company work? | `odoo_multi_company` |
| How to structure a new module? | `odoo_new_application` → then Model → Security → Views |
| What changed between Odoo versions? | `odoo_version_knowledge` |
| What is missing to meet standards? | `odoo_standards_compliance_plan` |
| Should I use ORM or SQL for this heavy case? | `odoo_sql_vs_orm` |

---

## Selected Skills

| Skill | Path | Covers |
| :--- | :--- | :--- |
| Master Router | `skills/core/odoo/SKILL.md` | Entry point, routing table, OCA non-negotiables |
| New Application | `skills/core/odoo_new_application/SKILL.md` | Scaffold, manifest, OCA directory structure, readme fragments |
| Architecture | `skills/core/odoo_architecture/SKILL.md` | Three-tier, module tree, version numbering, editions |
| Best Practices | `skills/core/odoo_best_practices/SKILL.md` | Naming, import order, forbidden patterns, deprecated APIs |
| Core Development | `skills/core/odoo_core_development/SKILL.md` | Decorators, `super()`, error handling, logging, i18n, crons |
| Fields | `skills/models/odoo_fields/SKILL.md` | All field types, computed, onchange, Properties field |
| Model Relations | `skills/models/odoo_model_relations/SKILL.md` | Many2one, One2many, Many2many, related, junction tables |
| Constraints | `skills/models/odoo_constraints/SKILL.md` | SQL constraints, `@api.constrains`, `@api.ondelete`, float tools |
| Inheritance | `skills/models/odoo_inheritance/SKILL.md` | Extension, prototype, mixin, delegation, XPath best practices |
| Model Patterns | `skills/models/odoo_model_patterns/SKILL.md` | `sudo()`, `ensure_one()`, access patterns |
| ORM API | `skills/models/odoo_orm_api/SKILL.md` | CRUD, search, `read_group`, `mapped`, `filtered` |
| Security | `skills/business/odoo_security_introduction/SKILL.md` | ACL CSV, `res.groups`, `ir.rule` record rules |
| Multi-Company | `skills/models/odoo_multi_company/SKILL.md` | `company_id`, `check_company`, multi-company domains |
| Wizards | `skills/models/odoo_wizards/SKILL.md` | `TransientModel`, wizard views and actions |
| Views Basic | `skills/views/odoo_views_basic/SKILL.md` | List, Form, Search, Activity, Calendar, Graph, Pivot |
| QWeb & Kanban | `skills/views/odoo_qweb_kanban/SKILL.md` | Kanban cards, QWeb directives, grouping, drag/drop |
| Reports | `skills/views/odoo_reports/SKILL.md` | QWeb PDF/HTML reports, `ir.actions.report`, templates |
| XLSX Reports | `skills/views/odoo_xlsx_reports/SKILL.md` | Excel/XLSX reports, OCA report_xlsx, wizard exports |
| Actions & Buttons | `skills/views/odoo_actions_buttons/SKILL.md` | Buttons, server actions, confirm attribute |
| UI Navigation | `skills/views/odoo_ui_navigation/SKILL.md` | Menus, `act_window`, context, domains, targets |
| UI Improvements | `skills/views/odoo_ui_improvements/SKILL.md` | Stat buttons, widgets, optional columns, decorators |
| Controllers | `skills/business/odoo_controllers/SKILL.md` | HTTP/JSON routes, `request`, CSRF, auth modes |
| OWL Frontend | `skills/views/odoo_owl_frontend/SKILL.md` | OWL 2.0 components, state, hooks, ORM service, legacy migration |
| Frontend Bootstrap | `skills/views/odoo_frontend_bootstrap/SKILL.md` | Bootstrap 5 utilities, BS4→BS5 map, dark mode, `audit_bootstrap.py` |
| Testing Core | `skills/devops/odoo_testing_core/SKILL.md` | `TransactionCase`, `Form`, `@users`, `freeze_time`, mocking |
| Linting & CI/CD | `skills/core/odoo_linting_cicd/SKILL.md` | Auditoría previa al despliegue, pruebas Odoo y seguridad de imágenes |
| Migrations | `skills/devops/odoo_migrations/SKILL.md` | Migration scripts, `openupgradelib`, version bump |
| Version Knowledge | `skills/core/odoo_version_knowledge/SKILL.md` | Version differences, breaking changes, audit baseline |
| Performance | `skills/business/odoo_performance_patterns/SKILL.md` | Batching, prefetch, `read_group`, N+1 avoidance |
| SQL vs ORM | `skills/business/odoo_sql_vs_orm/SKILL.md` | Decision framework for heavy data and reporting |
| Standards Compliance Plan | `skills/core/odoo_standards_compliance_plan/SKILL.md` | Scorecard, missing standards, remediation roadmap |
| Module Interaction | `skills/business/odoo_module_interaction/SKILL.md` | Cross-module deps, `Command` API, hooks |
| Infrastructure | `skills/devops/odoo_infrastructure/SKILL.md` | Workers, PostgreSQL, nginx, Docker/K8s, deployment |
| Architect Engineer | `skills/business/odoo_architect_engineer/SKILL.md` | Senior architect persona, system design, anti-patterns |
| Task Generation | `skills/core/odoo_task_generation/SKILL.md` | TDD task template, impact analysis, 3-option design |
| Big Data Patterns | `skills/business/odoo_bigdata_patterns/SKILL.md` | High-volume tables, SQL vs ORM, materialized views |
| Async Jobs | `skills/business/odoo_async_jobs/SKILL.md` | Queue jobs, background tasks, cron scheduling |
| SQL Views | `skills/models/odoo_sql_views/SKILL.md` | SQL views, materialized views, `_auto=False` |
| Indexing Strategy | `skills/models/odoo_indexing_strategy/SKILL.md` | Database indexes, btree, trigram, partial indexes |
| Profiling | `skills/devops/odoo_profiling/SKILL.md` | Profiling, `--log-sql`, query analysis |
| Transactions | `skills/models/odoo_transactions/SKILL.md` | Transactions, savepoints, cache invalidation |
| Mixins | `skills/models/odoo_mixins/SKILL.md` | Mixins, `mail.thread`, chatter, activities |

---

## Alternative Install Methods

### From a wheel (share with teammates)

```bash
cd /path/to/odoo-workbench
pip install build && python -m build --outdir dist/packages/0.0.1
# → dist/packages/0.0.1/odoo_dev_toolkit-0.0.1-py3-none-any.whl

pip install 'dist/packages/0.0.1/odoo_dev_toolkit-0.0.1-py3-none-any.whl[mcp,lab]'
```

### Standalone native bundle (PyInstaller)

```bash
python scripts/build_native.py --check   # Verify bundled assets without building
make native                              # Build dist/native/<os>-<arch>/odoo-dev
```

### pipx (global isolated)

```bash
pipx install '/path/to/odoo-skills[mcp,lab]'
# or: pipx install 'odoo-dev-toolkit[mcp,lab]'  (when published)
```

### Makefile shortcuts

```bash
make install       # uv sync core CLI and launch optional skill selector
make install-mcp   # Add optional MCP adapter
make native        # Build standalone native binary with PyInstaller
make test          # Run regression tests
make validate      # Validate skill catalog and evidence
make privacy       # Check files for private data before sharing
make inspect       # Launch MCP Inspector in browser
make build         # Build wheel + sdist in dist/packages/
make clean         # Remove dist/ and build artifacts
```


## Diseñar y comprobar un addon

`get_development_blueprint` devuelve recomendaciones de UX y un inventario
del scaffold por serie. La [skill de UX nativa](skills/views/odoo_user_experience/SKILL.md)
explica cómo elegir vista de entrada, navegación, widgets, avisos y pruebas.
El prompt MCP `new_module_workflow` reúne el flujo. La herramienta
`get_addon_template` lista archivos y devuelve uno por consulta.

La [matriz de widgets por versión](skills/views/odoo_user_experience/references/widgets-por-version.md)
incluye decisiones de distribución por tarea, campos compatibles y ejemplos
separados por serie. Para estudiar una vista concreta usa su modelo y tipo.

```shell
odoo-dev ux "cobranza de facturas" -v 19 --local
odoo-dev ux "account.move.line" -v 18 --view list --json
odoo-dev ux "oportunidades CRM" -v 20 --view kanban
odoo-dev ux -v 20 --view form --widget badges_selection --field-type selection
```

En MCP, `get_development_blueprint` admite `view_type`, `widget` y `field_type`.
La respuesta `experience` identifica la vista nativa y el origen de los widgets.
`--local` contrasta las huellas de los archivos de referencia con la serie
registrada. La CLI devuelve estado 1 si el caso exige revisión. Cuando el XML
o los assets cambian, revisa también el control [ux de CI](docs/installation-and-delivery.md#evidencia-de-interfaz).

La CLI usa la misma plantilla para Odoo 15–20.0 y exige una carpeta nueva.

```shell
odoo-dev scaffold example_items --odoo-version 18
odoo-dev validate-addon example_items --odoo-version 18
```

Para 20.0 la plantilla usa `ir.access.csv` y la guía distingue la API
pública de `read_group` y Owl 3. El soporte inicial de 20.0 se comprobó contra
código fuente y mediante validación estática. Los ejemplos de otras series
solo se exponen en 20.0 cuando tienen evidencia para esa serie.

La comprobación estática detecta problemas de sintaxis, orden de menús,
archivos declarados y algunas incompatibilidades. Instala y actualiza el
addon en una base desechable de la serie destino. Comprueba acceso y el
recorrido real en el navegador con el usuario que hará el trabajo.

## Auditoría obligatoria antes de desplegar

Para proyectos Odoo consultar `get_audit_checklist("ci/cd")` y
`read_skill_reference("odoo_linting_cicd", "security-gates.md", "19.0")`,
cambiando la serie por la real. La [matriz por etapa](skills/core/odoo_linting_cicd/references/security-gates.md)
explica qué usar, qué bloquea y cómo integrar el [script para Compose](skills/core/odoo_linting_cicd/assets/audit-release.sh)
en el pipeline existente. Ese script requiere la CLI de esta versión. La consulta
MCP no ejecuta comandos ni cambia CI/CD en los repositorios de aplicaciones.
Ver los [resultados de la prueba Docker del 15 de diciembre](docs/deployment-audit-2026-12-15.md) y el alcance de los hallazgos.

### Verificación del propio MCP

`make audit` necesita Bash, Python 3.12, uv y Trivy. La [CI](.github/workflows/test.yml)
fija versiones y comprueba secretos del árbol actual, dependencias de `uv.lock`
incluidas las de CI, vigencia de la base de Trivy y análisis estático de Python con
Bandit. Cualquier secreto detectado, hallazgo de Bandit o dependencia HIGH o
CRITICAL detiene el proceso. Se construye el paquete una vez y se prueba el
mismo wheel con Python 3.10 y 3.12. La CI no revisa el historial de Git ni
audita imágenes de proyectos externos.

Para activar la [publicación](.github/workflows/publish.yml) en el repositorio remoto:

1. Proteger la rama y los tags `v*`, exigir el check **Security and tests required**
   y revisión independiente de cambios al pipeline y a la política.
2. Crear el entorno GitHub `pypi`, limitar sus tags y exigir aprobación independiente
   donde el plan lo permita. Configurar en PyPI un [Trusted Publisher](https://docs.pypi.org/trusted-publishers/using-a-publisher/)
   para el repositorio, `publish.yml` y ese entorno. Revocar cualquier token antiguo
   una vez migrado. El nombre del entorno en YAML por sí solo no configura revisores.
3. El tag debe coincidir con `v` y la versión del proyecto. El job con OIDC
   solo recibe el artefacto verificado. `make publish` no permite subir a
   producción por fuera del flujo. `make publish-test` conserva TestPyPI con auditoría.

## Docker, debugging y TDD

La [guía de despliegue](skills/devops/odoo_infrastructure/references/docker-deployment.md)
incluye un Compose de desarrollo para Odoo 19, ejecución de tests en otro
proyecto Compose y comprobaciones para staging y producción. La
[guía TDD](skills/devops/odoo_testing_core/references/tdd.md) muestra cómo
convertir un requisito o fallo en una prueba de Odoo. Si el síntoma menciona
Docker, OOM o un error 502, el plan de debugging enlaza el recorrido de infraestructura.

## Reutilización y debugging

- `find_existing_addons("importación masiva por CSV", "19.0")` devuelve
  candidatos nativos y OCA, manifiestos por commit, licencia, dependencias y
  motivos de descarte. El índice contiene manifiestos revisados y marca los candidatos sin port para la serie.
  Un resultado vacío significa que el índice no ofrece candidato para la
  petición. Consulta las fuentes de búsqueda devueltas.
- `get_infrastructure_baseline` estima valores iniciales de PostgreSQL 17
  y workers Odoo a partir de presupuestos efectivos de CPU, RAM y concurrencia.
  Ver la [guía de cálculo](skills/devops/odoo_infrastructure/references/sizing-calculator.md).
- `get_debugging_plan("job duplicado tras deadlock", "18.0")` devuelve qué
  evidencia reunir y qué referencias leer de la skill de diagnóstico.
- `get_development_blueprint` incorpora revisión de arquitectura, datos,
  QA e ingeniería. Indica qué pruebas de instalación, comportamiento y carga
  debe aportar el proyecto antes de dar el addon por validado.

## Revisión de fiabilidad y debugging (2026-12-11)

El catálogo contiene 49 skills. Se corrigieron ejemplos por serie 15–19 y se añadió
`devops/odoo_debugging`: reproducción, hipótesis, corrección mínima y regresión,
con diagnóstico ORM/permisos/multiempresa, transacciones, jobs y rendimiento.

```text
find_skill_for_task("depurar error multiempresa en job", odoo_version="18.0")
read_skill("devops/odoo_debugging", odoo_version="18.0")
get_skill_status("models/odoo_orm_api")
get_code_examples("models/odoo_orm_api", odoo_version="18.0")
```

`read_skill`, `read_skill_reference` y `get_skill_section` aceptan `odoo_version`:
con ella ocultan bloques sin revisión vigente o incompatibles. Sin ella permiten
leer todas las variantes con advertencia. Las búsquedas y checklists sirven para
localizar orientación; no certifican código. Para obtener snippets usar siempre
`get_code_examples`, que exige versión explícita.

`review.json` registra el hash del documento y sus fuentes. Cambiar el documento
invalida la revisión; añadir una skill privada no hereda la revisión del catálogo.
Esto detecta cambios accidentales: **no es firma de confianza ni prueba ejecutada**.
`sources.json` registra hashes de snapshots públicos inspeccionados; una URL de
rama puede cambiar. Todos los ejemplos declaran `runtime_validation: not-run`.

Ver [informe de revisión](docs/reliability-audit.md) y
[procedimiento para incorporar casos](docs/maintenance.md). Reiniciar el cliente
MCP después de actualizar su instalación para cargar las herramientas nuevas.

## Autoría y Licencia (Modelo Dual: AGPL-3.0-only + Comercial)

Copyright (c) 2026 **Victor Alfonso Moran Gil** (`sourboy7@gmail.com`).

Este proyecto se distribuye bajo **Doble Licenciamiento (`AGPL-3.0-only OR LicenseRef-Commercial`)**:
- **Código abierto (`AGPL-3.0-only`):** uso, estudio y redistribución bajo los términos de la licencia GNU Affero General Public License v3.0 únicamente (ver [LICENSE](LICENSE)).
- **Licencia Comercial Propietaria:** para integrar, empaquetar, revender o explotar este motor, panel visual o catálogo dentro de productos propietarios o servicios SaaS cerrados sin las obligaciones copyleft de AGPLv3, consulta [COMMERCIAL-LICENSE.md](COMMERCIAL-LICENSE.md) o escribe a `sourboy7@gmail.com`.
