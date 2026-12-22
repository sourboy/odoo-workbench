# Distribución instalable para el equipo — Odoo Workbench

> **Versión actual:** `0.0.1` *(en auditoría y consolidación previa a `0.1.0`)*

**Odoo Workbench** (`odoo-dev-toolkit`) distribuye en un solo paquete Python las cuatro superficies integradas:

| Superficie | Comando / entrada | Requisitos |
| --- | --- | --- |
| TUI interactiva (Textual) | `odoo-workbench` o `odoo-workbench tui` | Base (incluido) |
| Terminal CLI (Typer + Rich) | `odoo-workbench <comando>` (alias `odoo-dev`, `odoo-dev-toolkit`) | Base (incluido) |
| Panel visual Owl 3 (solo lectura) | `odoo-workbench panel . --serve` o `--export panel.html` | Base (incluido) |
| Catálogo de guías / Skills | `odoo-workbench search`, `read`, `install`, `docs` | Base (incluido) |
| Servidor MCP para editores IA | `odoo-skills-mcp` / `odoo-skills-mcp setup` (32 herramientas `READ`) | Extra opcional `[mcp]` |
| Laboratorio Docker aislado | `odoo-workbench test <modulo> --run` | Extra opcional `[lab]` |

---

## 1. Generar la distribución (mantenedor)

Desde la raíz del repositorio `odoo-workbench`:

```bash
# 1. Verificar lockfile, catálogo, seguridad y suite completa
uv lock --check
python3 scripts/privacy.py
.venv-ci/bin/bandit -q --ignore-nosec -r src skills server.py
python -m odoo_dev.validate
PYTHONPATH=tests .venv/bin/python -m unittest discover -s tests

# 2. Construir wheel + sdist
uv build --out-dir dist/packages/0.0.1
.venv/bin/twine check dist/packages/0.0.1/*.whl dist/packages/0.0.1/*.tar.gz

# 3. (Opcional) Generar binario nativo standalone por SO
make native
```

Artefactos generados en `dist/packages/0.0.1/`:
- `odoo_dev_toolkit-0.0.1-py3-none-any.whl` (instalación recomendada para el equipo)
- `odoo_dev_toolkit-0.0.1.tar.gz` (paquete fuente)

---

## 2. Instalar en los equipos del equipo (en 1 solo comando)

### Opción A — `uv tool` directo desde GitHub (recomendada, sin clonar)

```bash
# Base (TUI + CLI + Panel Owl 3 + Skills)
uv tool install git+https://github.com/sourboy/odoo-workbench.git

# Completa con MCP y laboratorio Docker
uv tool install "odoo-dev-toolkit[mcp,lab] @ git+https://github.com/sourboy/odoo-workbench.git"

# Si el repositorio es privado (vía SSH)
uv tool install git+ssh://git@github.com/sourboy/odoo-workbench.git

# Actualizar en 1 comando
uv tool upgrade odoo-dev-toolkit
```

### Opción B — Script instalador de 1 línea (macOS, Linux y Windows)

Detecta automáticamente `uv`, `pipx` o crea un entorno virtual aislado sin tocar Python del sistema:

```bash
# macOS / Linux
curl -fsSL https://raw.githubusercontent.com/sourboy/odoo-workbench/main/scripts/install.sh | bash
# Con MCP + Docker + enlace a agentes IA (añade --ssh si el repo es privado):
curl -fsSL https://raw.githubusercontent.com/sourboy/odoo-workbench/main/scripts/install.sh | bash -s -- --full --link-agents
# Desinstalar:
curl -fsSL https://raw.githubusercontent.com/sourboy/odoo-workbench/main/scripts/install.sh | bash -s -- --uninstall
```

```powershell
# Windows PowerShell
irm https://raw.githubusercontent.com/sourboy/odoo-workbench/main/scripts/install.ps1 | iex
# Con MCP + Docker:
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/sourboy/odoo-workbench/main/scripts/install.ps1))) -Full -LinkAgents
```

### Opción C — Desde wheel offline (`uv tool`, `pipx` o `pip`)

```bash
uv tool install ./dist/packages/0.0.1/odoo_dev_toolkit-0.0.1-py3-none-any.whl
# o con extras:
uv tool install './dist/packages/0.0.1/odoo_dev_toolkit-0.0.1-py3-none-any.whl[mcp,lab]'
# o con pipx:
pipx install ./dist/packages/0.0.1/odoo_dev_toolkit-0.0.1-py3-none-any.whl
```

### Opción D — PyPI y Homebrew Tap (listos para `0.1.0`)

- **PyPI:** tras `uv build && twine upload dist/packages/0.1.0/*`, cualquier usuario podrá instalar con `uv tool install odoo-dev-toolkit` o `pipx install odoo-dev-toolkit`.
- **Homebrew (macOS/Linux):** copia [packaging/homebrew/odoo-workbench.rb](../packaging/homebrew/odoo-workbench.rb) al repositorio `sourboy/homebrew-tap` en `Formula/odoo-workbench.rb` con la URL y el `sha256` del release `v0.1.0` para habilitar:
  ```bash
  brew install sourboy/tap/odoo-workbench
  ```

### Opción E — Desarrollo editable desde el repositorio

```bash
uv sync --locked --extra mcp --extra lab
bash scripts/link-agents.sh
```

---

## 3. Verificación rápida post-instalación

Cada integrante del equipo puede confirmar su instalación en menos de 10 segundos:

```bash
odoo-workbench --version
odoo-workbench doctor
odoo-workbench workspace --no-input
odoo-workbench install --detected --dry-run
```

Si usa un editor con MCP (Cursor, VS Code, Claude Desktop, Windsurf, Zed, Antigravity):

```bash
odoo-skills-mcp setup
```

---

## 4. Flujo diario estándar del equipo

```bash
# 1. Preparar o abrir un espacio de trabajo Odoo
odoo-workbench workspace init mi_tienda -v 19 --docker --preview
odoo-workbench workspace init mi_tienda -v 19 --docker

# 2. Crear un módulo nuevo dentro del proyecto (autodetecta serie y addons/custom)
odoo-workbench new mi_modulo

# 3. Planificar antes de programar
odoo-workbench plan "Agregar reporte de margen por vendedor"

# 4. Revisar código, XML, seguridad y estilo OCA en un solo paso
odoo-workbench check .

# 5. Probar en Odoo dentro de Docker aislado
odoo-workbench test addons/custom/mi_modulo --run

# 6. Previsualizar y exportar paquete de producción (.tar.gz + .env)
odoo-workbench ship .
odoo-workbench ship . --apply
```

---

## 5. Verificar `0.0.1` en un equipo limpio (y criterios hacia `0.1.0`)

Instala el wheel `0.0.1` en un entorno limpio y comprueba desde una carpeta nueva:
1. `odoo-workbench --version` devuelve `0.0.1` y `odoo-workbench doctor` reporta `ok: true` con 52 guías y 32 operaciones.
2. `odoo-workbench` (o `odoo-workbench tui`) abre la interfaz con el flujo de **6 etapas** para técnicos (`1 Proyecto` → `6 Asistente`) y **5 acciones directas** para *Sin programación*.
3. Verifica los atajos rápidos: `Ctrl+P` (proyecto), `Ctrl+L` (nivel), `Ctrl+N` / `n` (siguiente paso), `Ctrl+T` (tema) y `/` (búsqueda global como `/fuentes` o `/exportar`).
4. Verifica el panel visual de solo lectura (`odoo-workbench panel . --serve`) y el empaquetado de producción (`odoo-workbench ship .` en vista previa).

El extra `[lab]` incorpora el cliente PostgreSQL y métricas locales de Docker. Para pruebas con Compose se requiere `docker compose version`. Archiva siempre juntos el paquete, su huella SHA-256, el commit de Git y los resultados de validación antes de promover la versión `0.1.0`.
