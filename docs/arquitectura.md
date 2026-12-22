# Arquitectura de Odoo Workbench

> **Versión actual:** `0.0.1`  
> Odoo Workbench adopta una arquitectura de **monolito modular (Clean Architecture)** donde las reglas de negocio, el catálogo de conocimiento y los controles de seguridad son independientes de la terminal, el panel web y el servidor MCP.

---

## 1. Capas y frontera de dependencias (DAG estricto)

```text
┌────────────────────────────────────────────────────────────────────┐
│  ADAPTADORES DE PRESENTACIÓN Y TRANSPORTE (capas delgadas)         │
│  · TUI Textual     src/odoo_dev/cli/desk.py (+ desk_actions.py)    │
│  · CLI Typer+Rich  src/odoo_dev/cli/app.py, adapter.py, commands/  │
│  · Panel Web Owl 3 src/odoo_dev/panel.py (solo lectura, loopback)  │
│  · Servidor MCP    src/odoo_skills_mcp/server.py (solo Effect.READ)│
└───────────────────────────────┬────────────────────────────────────┘
                                │
┌───────────────────────────────▼────────────────────────────────────┐
│  NÚCLEO UNIFICADO Y MOTOR DE OPERACIONES (cero UI / cero MCP)      │
│  · src/odoo_dev/core/         contracts, registry, dispatcher,     │
│                               ops_daily (check, ship)              │
│  · src/odoo_dev/operations/   engine, context, analysis, delivery, │
│                               extensions, website                  │
└───────────────────────────────┬────────────────────────────────────┘
                                │
┌───────────────────────────────▼────────────────────────────────────┐
│  MÓDULOS DE DOMINIO E INFRAESTRUCTURA LOCAL                        │
│  · Calidad/Seguridad: project, security_review, style, impact,     │
│                       addon_validation, graph, preflight, delivery │
│  · Entorno/Entrega:   workspace, hub, stack, bundle,               │
│                       bundle_templates, sizing, lab, maintain      │
│  · Conocimiento/IA:   api, ux, probe, wiki, learning, local_ai,    │
│                       sources, skills/ (52 guías, 130 documentos)  │
└────────────────────────────────────────────────────────────────────┘
```

La regla de frontera se valida automáticamente en `tests/test_import_graph.py`:
- El núcleo (`odoo_dev.core.*` y dominio) **no puede importar** `typer`, `click`, `rich`, `textual` ni `mcp`.
- El grafo de importaciones internas es estrictamente acíclico (DAG).

---

## 2. Contratos del núcleo puro (`src/odoo_dev/core/`)

Introducido en la arquitectura v2 (Fases 1 y 2 completadas):

1. **`Exit(IntEnum)` — códigos de salida semánticos:**
   - `0 OK`: consulta o vista previa completada sin bloqueos.
   - `1 BLOCKED`: bloqueo de calidad, seguridad, impacto o pruebas fallidas.
   - `2 USAGE`: argumentos inválidos o comando desconocido.
   - `3 ENVIRONMENT`: falta Docker, PostgreSQL, fuentes de Odoo o archivo esperado.
   - `4 DENIED`: permiso insuficiente según `ODOO_WORKBENCH_ROLE` o intento de escritura en modo `readonly`.
2. **`Effect(str, Enum)` — política de efecto y seguridad por construcción:**
   - `READ`: permitido en CLI, TUI, Panel Web y MCP.
   - `WRITE` y `RELEASE`: **prohibidos en MCP** (`Registry.operation(..., mcp=True)` lanza `ValueError` si `effect != Effect.READ`). Exigen rol autorizado y vista previa previa a escribir.
3. **`Result` y `Finding`:** contrato estructurado uniforme (`status`, `summary`, `findings`, `data`, `not_run`, `next`, `exit_code`) renderizable en `human`, `json`, `compact` y `toon`.
4. **`Registry` y `dispatch()`:** una operación declarada una vez (ej. `check` y `ship` en `core/ops_daily.py`) se proyecta automáticamente a la CLI Typer (`cli/adapter.py`), a la TUI (`desk_actions.py`) y, si es `READ` con `mcp=True`, al servidor MCP (`api.py` → `odoo_check`), eliminando parámetros marcados como `local_only`.

---

## 3. Superficies activas

| Superficie | Implementación | Garantía clave |
|---|---|---|
| **TUI** | `cli/desk.py` (Textual) | 6 etapas progresivas para perfiles técnicos, 5 acciones directas para *Sin programación*, encadenamiento `Ctrl+N`/`n`, búsqueda `/`, preferencias locales en SQLite (`~/.config/odoo-workbench/session.db`) |
| **CLI** | `cli/app.py` + `cli/adapter.py` (Typer + Rich) | Formatos `human`, `json`, `compact` y `toon`; comandos `odoo-workbench`, `odoo-dev` y `odoo-dev-toolkit` |
| **Panel Web** | `panel.py` (mini-runtime Owl 3) | Solo `GET`, solo loopback (`127.0.0.1`), export HTML offline con permisos `0600` y CSP fijada por hash SHA-256 |
| **MCP** | `odoo_skills_mcp/server.py` (FastMCP) | **32 herramientas de solo lectura** (`readOnlyHint=True`, `openWorldHint=False`) + prompt `new_module_workflow` |

---

## 4. Exportador de producción (`bundle.py` + `bundle_templates.py`)

El empaquetador `odoo-workbench ship` / `odoo-workbench stack export` genera un comprimido `.tar.gz` compacto y un `.env.production.example` externo con:
- **Dockerfile Multi-stage** (`# syntax=docker/dockerfile:1`: `deps-builder` → `addons-stage` → `runtime`), `USER odoo`, sin secretos en capas ni `sed`.
- **Addons inmutables en `/opt/odoo-addons`** (evita el `VOLUME ["/mnt/extra-addons"]` anónimo de la imagen oficial de Odoo que sombrea actualizaciones al recrear contenedores).
- **Configuración runtime segura**: `entrypoint.py` genera `/tmp/odoo-runtime.conf` (`0600` sobre `tmpfs` con `noexec,size=64m`) y hashea `admin_passwd` a PBKDF2-SHA512 en arranque.
- **Auto-upgrade selectivo sin Git en producción**: calcula SHA-256 completo por módulo durante el build (`/opt/odoo-addons/.addon-hashes.json`), toma `pg_advisory_lock(79104219)`, compara contra `ir_config_parameter` (`odoo_workbench.addon_hashes`) y ejecuta `odoo -u <solo_modificados> --stop-after-init` cuando cambia código Python, XML o CSV en módulos ya instalados.
- **3 perfiles con dimensionamiento automático**: `docker` (todo-en-uno), `cloud` (PostgreSQL separado con TLS `require`) y `bigdata` (PostgreSQL de alto volumen sin imponer ClickHouse), todos 100 % ajustables vía `.env.production` + `./deploy.sh redeploy`.

---

## 5. Cómo añadir una nueva operación

1. Implementa la lógica pura en el dominio (sin importar `typer`, `rich`, `textual` ni `mcp`) devolviendo un `Result`.
2. Regístrala en `src/odoo_dev/core/` indicando `effect`, `panel`, `audience`, `params`, `local_only` y `mcp` (`True` solo si `effect is Effect.READ`).
3. Añade pruebas unitarias y de contrato en `tests/` verificando:
   - Permisos (`reader` vs `developer` vs `maintainer`),
   - Aislamiento de red/entorno y limpieza de privacidad (`python3 scripts/privacy.py`),
   - Cumplimiento de fronteras (`tests/test_import_graph.py`).
