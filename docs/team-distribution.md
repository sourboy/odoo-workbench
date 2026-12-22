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

## 2. Instalar en los equipos del equipo

### Opción A — `uv tool` (recomendada, aislada y global)

```bash
# Instalación base (TUI + CLI + Panel Owl 3 + Skills)
uv tool install ./dist/packages/0.0.1/odoo_dev_toolkit-0.0.1-py3-none-any.whl

# Instalación completa con MCP y laboratorio Docker
uv tool install './dist/packages/0.0.1/odoo_dev_toolkit-0.0.1-py3-none-any.whl[mcp,lab]'
```

### Opción B — `pipx` o `pip` en entorno virtual

```bash
pipx install ./dist/packages/0.0.1/odoo_dev_toolkit-0.0.1-py3-none-any.whl
# o dentro de un venv del equipo:
python3 -m pip install ./dist/packages/0.0.1/odoo_dev_toolkit-0.0.1-py3-none-any.whl
```

### Opción C — Desarrollo editable desde el repositorio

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
