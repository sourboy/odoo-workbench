# Distribución instalable para el equipo — Odoo Workbench

**Odoo Workbench** (`odoo-dev-toolkit`) distribuye en un solo paquete Python las cuatro superficies integradas:

| Superficie | Comando / entrada | Requisitos |
| --- | --- | --- |
| Terminal CLI (Typer + Rich) | `odoo-workbench` (alias `odoo-dev`, `odoo-dev-toolkit`) | Base (incluido) |
| Panel visual Owl 3 (solo lectura) | `odoo-workbench panel . --serve` o `--export panel.html` | Base (incluido) |
| Catálogo de guías / Skills | `odoo-workbench search`, `read`, `install` | Base (incluido) |
| Servidor MCP para editores IA | `odoo-skills-mcp` / `odoo-skills-mcp setup` | Extra opcional `[mcp]` |
| Laboratorio Docker aislado | `odoo-workbench test <modulo> --run` | Extra opcional `[lab]` |

---

## 1. Generar la distribución (mantenedor)

Desde la raíz del repositorio:

```bash
# 1. Sincronizar y verificar lockfile + auditorías
uv lock --check
python3 scripts/privacy.py
.venv-ci/bin/bandit -q --ignore-nosec -r src skills server.py
python -m odoo_dev.validate
python -m unittest discover -s tests

# 2. Construir wheel + sdist
uv build --out-dir dist/packages/0.0.1
.venv/bin/twine check dist/packages/0.0.1/*.whl dist/packages/0.0.1/*.tar.gz

# 3. (Opcional) Generar binario nativo standalone por SO
make native
```

Artefactos generados en `dist/packages/0.0.1/`:
- `odoo_dev_toolkit-<version>-py3-none-any.whl` (instalación recomendada para el equipo)
- `odoo_dev_toolkit-<version>.tar.gz` (paquete fuente)

---

## 2. Instalar en los equipos del equipo

### Opción A — `uv tool` (recomendada, aislada y global)

```bash
# Instalación base (CLI + Panel Owl 3 + Skills)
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

Si usa un editor con MCP (Cursor, VS Code, Claude Desktop, Windsurf, Zed):

```bash
odoo-skills-mcp setup
```

---

## 4. Flujo diario estándar del equipo

```bash
# 1. Preparar o abrir un espacio de trabajo Odoo
odoo-workbench workspace

# 2. Crear un módulo nuevo dentro del proyecto (detecta versión y addons/custom)
odoo-workbench new mi_modulo

# 3. Planificar antes de programar
odoo-workbench plan "Agregar reporte de margen por vendedor"

# 4. Revisar código, estilo OCA y seguridad antes de subir
odoo-workbench review
odoo-workbench style
odoo-workbench panel . --serve
```

## Verificar la versión 0.0.1 en un equipo nuevo

Instala la rueda 0.0.1 en un entorno limpio. Desde otra carpeta comprueba `odoo-workbench --version` y abre `odoo-workbench tui`. Usa `/` para filtrar acciones, `Ctrl+G` para navegar por áreas, `10` para elegir el proyecto y `24` para ejecutar pruebas reales en Odoo (Docker). La opción `23` recuerda las fuentes de Odoo para la revisión técnica de entrega. Si no hay fuentes la interfaz explica el bloqueo.

El extra lab incorpora el cliente PostgreSQL y las métricas locales de Docker. Para realizar la comprobación de Compose de la suite se requiere que `docker compose version` funcione para ese usuario. En CI el complemento es obligatorio. Las pruebas opcionales de ClickHouse se ejecutan con chDB en un entorno aislado.

El paquete se verifica comparando su huella con la del manifiesto de distribución. Archiva juntos el paquete, la huella, la revisión del repositorio y los resultados. Una copia local compilada desde cambios sin confirmar debe tratarse como candidata de prueba. Nunca publiques sobre una versión ya entregada.
