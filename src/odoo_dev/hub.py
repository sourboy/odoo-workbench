"""Multi-project Architect Hub and portable AI documentation templates.

Provides an optional standardized layout for developers managing multiple Odoo
clients and versions (`core/`, `enterprise/`, `catalog/shared-addons/`,
`catalog/oca/`, `knowledge/cases/`, `knowledge/vault/`, `projects/`) while
keeping standalone/in-place workspaces 100% independent when no Hub is used.
"""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .inventory import read_source
from .sources import list_sources, series

DEFAULT_HUB = "~/Odoo"
HUB_MARKER = ".odoo-dev-hub.json"
ENVIRONMENT_DOC = "AMBIENTE.md"
HUB_SERIES = ("17.0", "18.0", "19.0")
HUB_DIRS = (
    "core",
    *(f"enterprise/{s}" for s in HUB_SERIES),
    *(f"catalog/shared-addons/{s}" for s in HUB_SERIES),
    *(f"catalog/oca/{s}" for s in HUB_SERIES),
    "knowledge/cases",
    "knowledge/vault",
    "projects",
)


def _clean_path(value):
    if not isinstance(value, (str, Path)) or not str(value).strip():
        raise ValueError("Indica una ruta local válida para el Hub.")
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise ValueError(f"Evita enlaces simbólicos en la raíz del Hub ({raw}).")
    path = raw.resolve()
    if any(c in str(path) for c in ",%\n\r\t") or str(path).strip() != str(path):
        raise ValueError(f"Elige una ruta sin comas, porcentajes ni saltos de línea: {path!r}.")
    if path == path.parent or path == Path.home().resolve():
        raise ValueError("Elige una subcarpeta dedicada para el Hub (por ejemplo ~/Odoo), no la raíz ni tu carpeta personal.")
    return path


def hub_registry_path():
    """Locate hub.json, automatically isolating when ODOO_DEV_HUB or ODOO_DEV_SOURCES is set."""
    explicit = os.environ.get("ODOO_DEV_HUB")
    if explicit:
        return Path(explicit).expanduser()
    sources_env = os.environ.get("ODOO_DEV_SOURCES")
    if sources_env:
        return Path(sources_env).expanduser().parent / "hub.json"
    return Path("~/.config/odoo-dev/hub.json").expanduser()


def active_hub(override=""):
    """Return the resolved active Hub Path if configured/overridden, else None."""
    if override:
        root = _clean_path(override)
        marker = root / HUB_MARKER
        if marker.is_symlink() or not marker.is_file():
            raise ValueError(f"No hay un Hub inicializado en {root}. Ejecuta 'odoo-dev workspace hub init {root}'.")
        return root
    reg = hub_registry_path()
    if not reg.exists():
        return None
    if reg.is_symlink():
        raise ValueError(f"Registro de Hub inválido (enlace simbólico): {reg}.")
    try:
        data = json.loads(read_source(reg))
        raw_root = data.get("hub") if isinstance(data, dict) else None
    except (OSError, ValueError, TypeError) as exc:
        raise ValueError(f"Registro de Hub inválido en {reg}.") from exc
    if not raw_root:
        return None
    root = _clean_path(raw_root)
    marker = root / HUB_MARKER
    if marker.is_symlink() or not marker.is_file():
        return None
    return root


def _save_active_hub(root):
    reg = hub_registry_path()
    if reg.exists() and reg.is_symlink():
        raise ValueError(f"Registro de Hub inválido (enlace simbólico): {reg}.")
    reg.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    payload = {"schema": 1, "hub": str(root)}
    with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=reg.parent, delete=False) as tmp:
        json.dump(payload, tmp, indent=2, ensure_ascii=False)
        tmp.write("\n")
        staged = Path(tmp.name)
    staged.chmod(0o600)
    staged.replace(reg)


def _hub_readme():
    return """# Odoo Architect Hub

Estructura centralizada para gestionar múltiples clientes y series de Odoo sin duplicar motores ni mezclar datos entre proyectos.

## Mapa de carpetas

- `core/` · Checkouts oficiales de Odoo por serie (`17.0/`, `18.0/`, `19.0/`) en solo lectura.
- `enterprise/<serie>/` · Copias autorizadas de Odoo Enterprise por serie (`web_enterprise`).
- `catalog/shared-addons/<serie>/` · Tus propios módulos transversales reutilizables entre clientes.
- `catalog/oca/<serie>/<repo>/` · Caché local de repositorios OCA por serie.
- `knowledge/cases/` · Casos técnicos verificados y anónimos (`odoo-dev wiki`).
- `knowledge/vault/` · Notas privadas o bóveda local (`odoo-dev learn`).
- `projects/` · Proyectos aislados por cliente (`odoo-dev workspace init <cliente> -v <serie> --docker`).

## Comandos habituales

```sh
# Ver estado completo del Hub y todos los proyectos
odoo-dev workspace hub status

# Crear un proyecto dentro de projects/ reutilizando recursos del Hub
odoo-dev workspace init cliente_norte -v 19 --docker --preview
odoo-dev workspace init cliente_norte -v 19 --docker

# O crear un proyecto suelto fuera del Hub cuando quieras (ambas opciones conviven)
mkdir /otra/ruta/mi_tienda && cd /otra/ruta/mi_tienda
odoo-dev workspace init . -v 19 --docker
```
"""


def _hub_agents_md():
    return """# Instrucciones para Agentes de IA (Odoo Architect Hub)

Estás en la raíz de un **Hub multi-proyecto de Odoo**. Respeta estrictamente el aislamiento entre capas:

1. **Nunca modifiques `core/`, `enterprise/` ni `catalog/oca/`** salvo petición explícita de mantenimiento de repositorios base.
2. **Nunca mezcles datos ni código exclusivo de un cliente en `catalog/shared-addons/`** ni en `knowledge/cases/`.
3. **Para trabajar en un cliente concreto**, entra primero a su carpeta en `projects/<cliente>/`, lee su `AGENTS.md` y su carpeta `docs/` (`context.md`, `architecture.md`, `requirements.md`).
4. **Usa `odoo-dev`** para verificar siempre la serie real antes de proponer o editar código (`plan`, `verify`, `validate-addon`, `style`, `security`, `preflight`).
"""


def project_ai_files(name, target_series, mode):
    """Return portable, privacy-safe AI & documentation templates for any new Odoo workspace."""
    major = target_series.split(".")[0]
    run_hint = "./odoo-local"
    return {
        "AGENTS.md": f"""# Guía para Agentes de IA · {name} (Odoo {target_series})

Este proyecto usa **Odoo {target_series}** (modo `{mode}`) gestionado con `odoo-dev`.
Cualquier asistente de IA (Antigravity, Claude Code, Codex, Copilot, Cursor, Kiro) debe seguir estas reglas:

## 1. Contexto obligatorio antes de programar
Lee estos documentos del proyecto antes de diseñar o modificar módulos:
- `docs/context.md` · Negocio del cliente, localización/país, multiempresa y volumen de datos.
- `docs/architecture.md` · Decisiones técnicas (ADR), modelos extendidos e integraciones.
- `docs/requirements.md` · Requerimientos funcionales activos y criterios de aceptación.

## 2. Dónde escribir y qué es solo lectura
- **Código exclusivo de este proyecto (EDITABLE):** `addons/custom/`
- **Módulos propios reutilizados (SOLO LECTURA aquí):** `addons/shared/`
- **Repositorios OCA y terceros (SOLO LECTURA):** `addons/oca/` y `addons/third-party/`
- **Odoo Enterprise / Core (SOLO LECTURA):** `addons/enterprise/` y fuentes base.

## 3. Flujo obligatorio con `odoo-dev`
La serie `{target_series}` ya está fijada en `.odoo-dev-project.json`. Ejecuta:
1. Planificar y verificar API real: `odoo-dev plan "TAREA"` y `odoo-dev verify --model MODELO -v {major}`
2. Crear o validar estructura: `odoo-dev scaffold addons/custom/mi_modulo -v {major}` y `odoo-dev validate-addon addons/custom/mi_modulo`
3. Revisar estilo OCA y seguridad: `odoo-dev style addons/custom --strict` y `odoo-dev security addons/custom --strict`
4. Control previo de impacto: `odoo-dev preflight .` y pruebas reales con `{run_hint} test mi_modulo`

Nunca guardes credenciales, tokens, rutas personales ni volcados de clientes en Git.
""",
        "docs/context.md": f"""# Contexto del proyecto · {name}

- **Serie de Odoo:** {target_series}
- **Edición prevista:** Community / Enterprise (confirmar autorización)
- **País / localización fiscal:** Pendiente de definir
- **Multiempresa / multimoneda:** Pendiente de definir
- **Volumetría estimada:** Indicar tablas críticas si superan 100k registros (activar `--workflow bigdata`).

## Reglas de negocio clave
Describe aquí el giro del cliente y las restricciones operativas que ningún cambio debe romper.
""",
        "docs/architecture.md": f"""# Arquitectura y decisiones técnicas · {name}

## Mapa de módulos en `addons/custom/`
| Módulo | Propósito | Dependencias clave |
| :--- | :--- | :--- |
| *(pendiente)* | Documentar cada addon propio creado | `base` |

## Módulos reutilizados (`shared` / `OCA` / `third-party`)
Registra aquí qué repositorios externos o compartidos usa este proyecto y por qué se eligieron antes de programar desde cero.

## Integraciones y seguridad
Documenta webhooks, APIs externas, grupos de permisos (`res.groups`) y reglas por registro (`ir.rule`).
""",
        "docs/requirements.md": f"""# Requerimientos activos · {name}

## Pendientes
- [ ] Definir primer requerimiento funcional y criterios de aceptación.

## Entregados y verificados
- *(ninguno todavía)*
""",
    }


def _atomic_write_private(dest, content):
    if dest.exists() and dest.is_symlink():
        raise ValueError(f"No se permite escribir sobre un enlace simbólico: {dest}.")
    with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=dest.parent, delete=False) as tmp:
        tmp.write(content)
        staged = Path(tmp.name)
    staged.chmod(0o600)
    staged.replace(dest)


def hub_environment_md(info, projects=()):
    """Render AMBIENTE.md describing a full Multi-Project Architect Hub."""
    hub_root = info["hub"]
    core_list = ", ".join(f"{k} (`{v}`)" for k, v in sorted(info["core_series"].items())) or "Ninguna todavía (coloca checkouts en `core/`)"
    ent_list = ", ".join(info["enterprise_series"]) or "Ninguna todavía (coloca `web_enterprise` en `enterprise/<serie>/`)"
    shared_rows = "\n".join(
        f"| `{s}` | {info['shared_addons'].get(s, 0)} addons en `catalog/shared-addons/{s}/` | "
        f"{', '.join(info['oca_repos'].get(s, ())) or 'ninguno'} |"
        for s in HUB_SERIES
    )
    proj_rows = "\n".join(
        f"| `{p['name']}` | {p['series']} | `{p.get('mode', 'local')}` | `{p['database']}` | `http://127.0.0.1:{p['port']}/web/login` | `{p['root']}` |"
        for p in projects
    ) or "| *(sin proyectos todavía)* | - | - | - | - | Crea uno con `odoo-dev workspace init cliente -v 19 --docker` |"
    return f"""# Mapa de tu Ambiente Completo · Odoo Architect Hub

- **Tipo de ambiente:** Ambiente Completo Multi-Proyecto (Hub centralizado)
- **Raíz del Hub:** `{hub_root}`
- **Fichas técnicas verificadas (`knowledge/cases/`):** {info['knowledge_cases']}

> Este documento (`{ENVIRONMENT_DOC}`) es local a tu máquina (excluido de Git) y muestra cómo está repartido todo tu ecosistema. Se actualiza automáticamente al ejecutar `odoo-dev workspace hub init {hub_root}` o al crear proyectos en `projects/`.

## 1. Cómo están repartidas tus carpetas

```text
{hub_root}/
├── AMBIENTE.md                  <- Este mapa vivo de tu ecosistema completo
├── AGENTS.md                    <- Reglas globales para cualquier agente de IA
├── core/                        <- Código fuente oficial de Odoo por serie (solo lectura)
├── enterprise/                  <- Copias autorizadas de Odoo Enterprise por serie (solo lectura)
│   ├── 17.0/
│   ├── 18.0/
│   └── 19.0/
├── catalog/                     <- Tu biblioteca reutilizable entre proyectos
│   ├── shared-addons/           <- Tus módulos propios transversales por serie (17.0, 18.0, 19.0)
│   └── oca/                     <- Caché local de repositorios OCA por serie (17.0, 18.0, 19.0)
├── knowledge/                   <- Memoria técnica transversal (fuera del Git de clientes)
│   ├── cases/                   <- Casos verificados con `odoo-dev wiki`
│   └── vault/                   <- Notas privadas conectadas con `odoo-dev learn`
└── projects/                    <- Tus proyectos aislados (1 carpeta = 1 cliente + puerto + BD)
```

## 2. Inventario actual del catálogo reutilizable

- **Fuentes Core detectadas:** {core_list}
- **Series Enterprise listas:** {ent_list}

| Serie | Módulos propios (`shared-addons`) | Repositorios OCA en caché (`catalog/oca`) |
| :--- | :--- | :--- |
{shared_rows}

## 3. Proyectos aislados en `projects/`

| Proyecto | Serie | Modo | Base de datos | Acceso HTTP local | Carpeta |
| :--- | :--- | :--- | :--- | :--- | :--- |
{proj_rows}

## 4. Dónde va la documentación para ti y para cualquier IA

- **Contexto exclusivo de cada cliente:** dentro de `projects/<cliente>/AGENTS.md` y `projects/<cliente>/docs/` (`context.md`, `architecture.md`, `requirements.md`). Esos archivos son portátiles y sí van en el Git del cliente.
- **Conocimiento técnico reutilizable entre clientes:** dentro de `knowledge/cases/` (`odoo-dev wiki`) y `knowledge/vault/` (`odoo-dev learn`), anónimo y filtrado por versión.

## 5. Comandos rápidos

```sh
# Ver estado global del Hub
odoo-dev workspace hub status

# Crear un proyecto nuevo dentro del Hub reutilizando catálogo en solo lectura
odoo-dev workspace init mi_cliente -v 19 --docker --with-shared --use-oca reporting-engine

# Crear un mono-ambiente separado (fuera del Hub) cuando quieras trabajar aislado
mkdir /otra/ruta/proyecto_suelto && cd /otra/ruta/proyecto_suelto
odoo-dev workspace init . -v 19 --docker
```
"""


def _classify_addon_path(path_str, root, spec):
    p = Path(path_str)
    if p == root / "addons/custom":
        return "EDITABLE · código exclusivo de este proyecto"
    if p == root / "addons/shared" or (spec.get("shared") and str(p) == spec.get("shared")):
        return "SOLO LECTURA · módulos propios reutilizables (`shared`)"
    if p == root / "addons/enterprise" or (spec.get("enterprise") and str(p) == spec.get("enterprise")):
        return "SOLO LECTURA · Odoo Enterprise"
    if spec.get("source") and p.is_relative_to(Path(spec["source"])):
        return "SOLO LECTURA · fuente base oficial de Odoo"
    return "SOLO LECTURA · repositorio OCA / terceros"


def workspace_environment_md(result, *, hub_root=None):
    """Render AMBIENTE.md describing a single Odoo workspace (mono-environment or Hub-connected)."""
    root = Path(result["root"])
    s = result["settings"]
    major = s["series"].split(".")[0]
    is_docker = s.get("mode") == "docker"
    resolved_hub = Path(hub_root).resolve() if hub_root else active_hub()
    linked_to_hub = bool(
        resolved_hub and (
            root.is_relative_to(resolved_hub)
            or any(not Path(p).is_relative_to(root) and Path(p).is_relative_to(resolved_hub) for p in result["addons_path"])
        )
    )
    if linked_to_hub:
        kind = f"Proyecto aislado conectado a tu Ambiente Completo (Hub: `{resolved_hub}`)"
    else:
        kind = "Mono-ambiente independiente (proyecto separado)"
    runtime_tree = (
        "├── .secrets/                    <- Passwords locales generados (0700, fuera de Git)\n"
        "├── compose.yaml                 <- Odoo + PostgreSQL 17 endurecidos (solo 127.0.0.1)\n"
        "└── odoo-local                   <- Lanzador local (init | start | stop | logs | test)"
        if is_docker else
        "├── .venv/                       <- Entorno Python exclusivo de este proyecto\n"
        "├── config/local.conf            <- Configuración privada local (0600, fuera de Git)\n"
        "├── data/                        <- Filestore local de esta base de datos\n"
        "└── odoo-local                   <- Lanzador local con entorno limpio"
    )
    path_lines = "\n".join(
        f"{idx}. `{path}` — *{_classify_addon_path(path, root, s)}*"
        for idx, path in enumerate(result["addons_path"], start=1)
    )
    return f"""# Mapa de tu Ambiente · {s['name']} (Odoo {s['series']})

| Propiedad | Valor |
| :--- | :--- |
| **Tipo de organización** | {kind} |
| **Carpeta raíz** | `{root}` |
| **Serie y edición** | Odoo `{s['series']}` · `{result['edition']}` |
| **Modo de ejecución** | `{'Docker Compose endurecido' if is_docker else 'Fuentes locales + PostgreSQL local'}` |
| **URL de acceso local** | `http://127.0.0.1:{s['port']}/web/login` |
| **Base de datos local** | `{s['database']}` |

> Este archivo (`{ENVIRONMENT_DOC}`) es tu guía local del entorno (está en `.gitignore` para no exponer tus rutas ni puertos en Git). Se actualiza automáticamente cada vez que ejecutas `odoo-dev workspace refresh .`.

## 1. Cómo están repartidas las carpetas de este proyecto

```text
{root.name}/
├── AMBIENTE.md                  <- Este mapa local de tu ambiente (ignorado por Git)
├── AGENTS.md                    <- Punto de entrada para cualquier IA (versionable en Git)
├── .odoo-dev-project.json       <- Fija Odoo {s['series']} automáticamente (versionable en Git)
├── .odoo-dev.json               <- Metadatos locales del workspace (ignorado por Git)
├── docs/                        <- Documentación del proyecto para humanos e IA (versionable en Git)
│   ├── context.md               <- Giro del negocio, país/fiscalidad, multiempresa y volumetría
│   ├── architecture.md          <- Mapa de módulos propios, reutilizados, integraciones y seguridad
│   └── requirements.md          <- Requerimientos funcionales activos y entregados
├── addons/
│   ├── custom/                  <- ÚNICA carpeta editable para módulos exclusivos de este proyecto
│   ├── shared/                  <- Módulos propios reutilizables (solo lectura aquí)
│   ├── oca/                     <- Repositorios OCA (1 repositorio por subcarpeta, solo lectura)
│   ├── third-party/             <- Módulos de terceros (solo lectura)
│   └── enterprise/              <- Copia local opcional de Enterprise (vacía si viene externa)
├── backups/                     <- Respaldos locales BD + filestore (fuera de Git)
├── config/
│   └── production.conf.example  <- Plantilla inactiva de referencia para producción
{runtime_tree}
```

## 2. Orden exacto de carga de módulos (`addons_path` activo)

{path_lines}

## 3. Cómo usar la documentación con cualquier IA

1. Completa `docs/context.md` y `docs/requirements.md` con las reglas del proyecto.
2. Abre esta carpeta en tu asistente (Antigravity, Claude Code, Codex, Copilot, Cursor o Kiro): leerá `AGENTS.md` automáticamente.
3. Como `.odoo-dev-project.json` ya declara `{s['series']}`, puedes consultar directo sin repetir `-v`:
   - `odoo-dev plan "Describir requerimiento"`
   - `odoo-dev style addons/custom --strict`
   - `odoo-dev security addons/custom --strict`
   - `odoo-dev preflight .`

## 4. Comandos diarios de este ambiente

```sh
# Inicializar base (primera vez) y arrancar Odoo
./odoo-local init
./odoo-local

# Crear un módulo nuevo y actualizar este mapa + rutas
odoo-dev scaffold addons/custom/mi_modulo -v {major}
odoo-dev workspace refresh .
```
"""


def write_hub_environment_doc(root, projects=()):
    root = _clean_path(root)
    info = hub_status(root, require_initialized=True)
    dest = root / ENVIRONMENT_DOC
    _atomic_write_private(dest, hub_environment_md(info, projects=projects))
    return str(dest)


def init_hub(folder=DEFAULT_HUB, *, preview=False, projects=()):
    root = _clean_path(folder)
    marker = root / HUB_MARKER
    already = marker.is_file()
    if marker.is_symlink():
        raise ValueError(f"Marcador de Hub inválido (enlace simbólico): {marker}.")
    planned_dirs = [d for d in HUB_DIRS if not (root / d).exists()]
    for d in HUB_DIRS:
        target = root / d
        if target.is_symlink() or (target.exists() and not target.is_dir()):
            raise ValueError(f"Ruta incompatible dentro del Hub: {target}.")
    status = "preview" if preview else ("updated" if already else "created")
    if not preview:
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        for d in HUB_DIRS:
            (root / d).mkdir(parents=True, exist_ok=True)
        meta = {"schema": 1, "series": list(HUB_SERIES)}
        if not marker.exists():
            with marker.open("x", encoding="utf-8", newline="\n") as handle:
                json.dump(meta, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
            marker.chmod(0o600)
        for filename, body in (("README.md", _hub_readme()), ("AGENTS.md", _hub_agents_md())):
            dest = root / filename
            if not dest.exists():
                with dest.open("x", encoding="utf-8", newline="\n") as handle:
                    handle.write(body)
                dest.chmod(0o600)
        _save_active_hub(root)
        core_dir = root / "core"
        if any((p / "odoo/release.py").is_file() for p in core_dir.iterdir() if p.is_dir() and not p.is_symlink()):
            list_sources(core_dir, register=True)
    info = hub_status(root, require_initialized=not preview)
    info["status"] = status
    info["planned_dirs"] = planned_dirs
    info["environment_doc"] = str(root / ENVIRONMENT_DOC)
    if not preview:
        _atomic_write_private(root / ENVIRONMENT_DOC, hub_environment_md(info, projects=projects))
    return info


def _count_addons(folder):
    if not folder.is_dir() or folder.is_symlink():
        return 0
    return sum(
        1 for item in folder.iterdir()
        if item.is_dir() and not item.name.startswith(".") and not item.is_symlink() and (item / "__manifest__.py").is_file()
    )


def _list_oca_repos(folder):
    if not folder.is_dir() or folder.is_symlink():
        return []
    return sorted(
        item.name for item in folder.iterdir()
        if item.is_dir() and not item.name.startswith(".") and not item.is_symlink() and _count_addons(item) > 0
    )


def hub_status(folder="", *, require_initialized=False):
    if folder:
        root = _clean_path(folder)
    else:
        root = active_hub()
        if root is None:
            return {
                "configured": False,
                "hub": None,
                "default_suggestion": str(Path(DEFAULT_HUB).expanduser()),
                "core_series": {},
                "enterprise_series": [],
                "shared_addons": {},
                "oca_repos": {},
                "knowledge_cases": 0,
                "projects_dir": None,
            }
    initialized = (root / HUB_MARKER).is_file() and not (root / HUB_MARKER).is_symlink()
    if require_initialized and not initialized:
        raise ValueError(f"No hay un Hub inicializado en {root}. Ejecuta 'odoo-dev workspace hub init {root}'.")
    core_series = {}
    core_dir = root / "core"
    if core_dir.is_dir() and not core_dir.is_symlink():
        try:
            detected = list_sources(core_dir, register=False)
            core_series = detected["sources"]
        except ValueError:
            core_series = {}
    enterprise_series = [
        s for s in HUB_SERIES
        if (root / "enterprise" / s / "web_enterprise/__manifest__.py").is_file()
    ]
    shared_addons = {
        s: _count_addons(root / "catalog/shared-addons" / s)
        for s in HUB_SERIES
    }
    oca_repos = {
        s: _list_oca_repos(root / "catalog/oca" / s)
        for s in HUB_SERIES
    }
    cases_dir = root / "knowledge/cases"
    cases = (
        sum(1 for f in cases_dir.glob("*.md") if f.is_file() and not f.is_symlink())
        if cases_dir.is_dir() and not cases_dir.is_symlink() else 0
    )
    current = active_hub()
    return {
        "configured": initialized,
        "active": bool(current and current == root),
        "hub": str(root),
        "environment_doc": str(root / ENVIRONMENT_DOC) if initialized else None,
        "projects_dir": str(root / "projects"),
        "core_series": core_series,
        "enterprise_series": enterprise_series,
        "shared_addons": shared_addons,
        "oca_repos": oca_repos,
        "knowledge_cases": cases,
    }


def resolve_hub_resources(hub_root, target_series, *, with_enterprise=False, with_shared=False, use_oca=()):
    """Resolve optional reusable paths from an initialized Hub for a target Odoo series."""
    root = active_hub(hub_root) if isinstance(hub_root, (str, Path)) and str(hub_root) else active_hub()
    if root is None:
        raise ValueError("No hay un Hub activo. Inicialízalo con 'odoo-dev workspace hub init' o pasa --hub RUTA.")
    ver = series(target_series)
    resolved = {"hub": str(root), "enterprise": "", "shared": "", "oca": []}
    if with_enterprise:
        ent = root / "enterprise" / ver
        if not (ent / "web_enterprise/__manifest__.py").is_file():
            raise ValueError(f"Falta web_enterprise en {ent}. Coloca ahí tu copia autorizada de Enterprise {ver}.")
        resolved["enterprise"] = str(ent)
    if with_shared:
        shared = root / "catalog/shared-addons" / ver
        if _count_addons(shared) == 0:
            raise ValueError(f"No hay addons reutilizables en {shared} todavía.")
        resolved["shared"] = str(shared)
    for repo_name in use_oca:
        if not isinstance(repo_name, str) or "/" in repo_name or "\\" in repo_name or repo_name.startswith("."):
            raise ValueError(f"Nombre de repositorio OCA inválido en el Hub: {repo_name!r}.")
        repo = root / "catalog/oca" / ver / repo_name
        if _count_addons(repo) == 0:
            raise ValueError(f"No se encontró el repositorio OCA {repo_name!r} con addons en {repo}.")
        resolved["oca"].append(str(repo))
    return resolved
