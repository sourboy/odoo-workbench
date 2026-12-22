# Odoo Workbench (Odoo Dev) para equipos y asistentes

## Un solo motor

```text
Terminal (odoo-workbench / odoo-dev, Typer + Rich) ─┐
TUI interactiva (Textual, 6 etapas / 5 directas)    ├──▶ odoo_dev.core + operations (motor puro)
Panel visual Owl 3 (solo lectura)                   │    ├── api (32 operaciones + 52 skills)
Servidor MCP opcional (odoo-skills-mcp)             │    ├── project / style / security / impact
CLI local → new / check / test / ship / stack ──────┘    └── workspace / hub / stack / bundle / lab
```

El paquete distribuible es `odoo-dev-toolkit` (versión actual **`0.0.1`**) y publica los comandos
`odoo-workbench`, `odoo-dev`, `odoo-dev-toolkit` y `odoo-skills-mcp` por
compatibilidad. El paquete Python `odoo_dev` contiene el núcleo puro (`odoo_dev.core`),
el motor desacoplado de la CLI, el subpaquete `odoo_dev.cli` (única capa que importa
Typer, Rich y Textual), el panel Owl 3, el catálogo empaquetado y la skill breve de entrada.
La instalación base requiere Python 3.10+, `defusedxml`, `rich`, `textual`, `toon-format` y `typer`.
`odoo_skills_mcp` conserva el servidor, el asistente de configuración y las
importaciones anteriores. Las 32 operaciones de lectura (`31` del catálogo + `odoo_check`)
se registran en solo lectura (`readOnlyHint=True`). El servidor conserva el prompt `new_module_workflow`.
Crear archivos, empaquetar producción (`ship`/`stack export`) y arrancar contenedores son operaciones exclusivas de uso local.
Consulta la [guía de arquitectura](arquitectura.md), los [casos de uso](casos-de-uso.md),
la [guía de distribución para equipos](team-distribution.md) y el
[asistente de instalación y la política de entrega](installation-and-delivery.md).

| Instalación desde el repositorio | Resultado |
| --- | --- |
| `python -m pip install -e .` | Motor y CLI |
| `python -m pip install -e '.[mcp]'` | Incluye el servidor y el inspector |
| `python -m pip install -e '.[lab]'` | Incluye el cliente de Docker |
| `uv sync --locked --extra mcp --extra lab` | Entorno editable con ambos adaptadores |

Para conservar un servidor MCP al sincronizar con uv incluir siempre el extra
`mcp`. Para conservar el laboratorio incluir también `lab`. El modo editable
lee los cambios del checkout. Los clientes con una sesión MCP abierta
necesitan reconectar el proceso tras cambios de Python. Un wheel instalado
requiere reinstalación para cambiar el código incluido.

## Desarrollo local y cambios propuestos por IA

Usa el [asistente de proyectos](../skills/devops/odoo_workspace/references/primer-proyecto.md)
con `odoo-dev workspace`. En un proyecto existente, conserva su estructura.
`check_odoo_workspace` revisa rutas y `review_odoo_change` devuelve el diagnóstico
de `odoo-dev preflight` para una o dos carpetas sin ejecutar Git ni código de addons.
La CLI añade la comparación contra un commit local. Consulta el
[procedimiento de revisión](../skills/core/odoo_review_audit/references/revision-de-cambios.md).

## Asistentes locales y remotos

Desde este checkout, con la instalación editable en `.venv`, ejecutar
`bash scripts/link-agents.sh` en macOS o Linux. Crea enlaces a la CLI en
`~/.local/bin` y a la misma [skill de entrada](../src/odoo_dev/odoo-dev/SKILL.md)
en `~/.agents/skills`, además de `~/.claude/skills` y `~/.copilot/skills` si
existen los directorios de esos clientes. Respeta los enlaces existentes y
se detiene ante un conflicto. Si se mueve el checkout, revisar los enlaces.
Agregar `~/.local/bin` al PATH de la terminal o usar la ruta absoluta.

La ruta común figura en las guías de [Codex](https://developers.openai.com/codex/skills/),
[Gemini CLI](https://geminicli.com/docs/cli/skills/), [OpenCode](https://opencode.ai/docs/skills/)
y [Zed](https://zed.dev/docs/ai/skills). [Claude Code](https://code.claude.com/docs/en/skills)
también admite su directorio personal. La detección depende del cliente y de
sus opciones de confianza. Abrir una sesión nueva y pedir que ejecute
`odoo-dev doctor --json`. Para otros clientes con terminal compartir la
salida de `odoo-dev instructions`. En un cliente con MCP local se puede apuntar
a la ruta absoluta de `.venv/bin/odoo-skills-mcp`. Un chat sin acceso al equipo
puede leer una salida anonimizada o el texto de la skill. La instalación local
no le da acceso al disco ni ejecuta acciones remotas.

## Flujo de trabajo

Ejecutar dentro del proyecto, seleccionando la serie real de Odoo. Estos
ejemplos usan la serie 19. Las operaciones de lectura también admiten
`--json` al final para automatización. La salida compacta de `plan` admite
`--full` para obtener fuentes, UX, plan completo y criterios de aceptación.

```bash
odoo-dev doctor --json
odoo-dev inspect . --json
odoo-dev inspect addons/mi_modulo --full
odoo-dev plan "Reporte contable multiempresa con ClickHouse" -v 19 --operation report --record-count 10000000
odoo-dev reuse "Reporte Excel" -v 19
odoo-dev search "memoria en campos calculados" -v 19
odoo-dev read odoo_bigdata_patterns -v 19 --reference store-true-trap.md
odoo-dev debug "OOM al actualizar módulo contable" -v 19
odoo-dev review addons/mi_modulo -v 19 --strict --json
odoo-dev impact addons -v 19 --strict --json
odoo-dev tools
odoo-dev call get_audit_checklist '{"area":"ci/cd"}'
```

Desde Python se puede usar directamente el motor. Las operaciones de
`odoo_dev.api` conservan las respuestas históricas en texto o JSON serializado.
Los módulos especializados devuelven estructuras de Python.

```python
from pathlib import Path
from odoo_dev.project import inspect_project, review_project

inventory = inspect_project(Path("addons"))
audit = review_project(Path("addons"), "19.0")
```

- `inspect` examina manifiestos literales, dependencias locales, duplicados,
  ciclos, checkout y señales de infraestructura. El resumen muestra hasta
  12 addons. `--full` añade modelos, herencias, campos y vistas declarados
  literalmente. No carga código del proyecto ni abre la base. Los módulos
  fuera del árbol pueden existir en otro addons_path. No inferir edición,
  versión activa, volumen real ni instalación a partir de los archivos.
- `review` recorre todos los addons en el alcance, incluidos los omitidos
  del resumen. Una exploración incompleta, serie incompatible o errores
  estáticos producen código 1. Usa una raíz acotada por serie. El recorrido
  omite directorios ocultos y de datos, no sigue enlaces a directorios y se
  limita a 20 000 carpetas o 2 000 addons. `sudo()`, ciertos SQL dinámicos,
  commits y falta aparente de tests requieren revisión. `--strict` falla
  también por advertencias. Un resultado limpio no autoriza el despliegue.
- `impact` compara los addons con Git o con otra carpeta y selecciona los
  consumidores que deben probarse. Consultar la [guía de verificación de
  cambios](change-impact.md) antes de usar `--run` o conectarlo a CI.
- `odoo-dev call` acepta únicamente operaciones registradas. Usar
  `odoo-dev tools` para consultar nombres y argumentos. Una búsqueda local
  sin coincidencias no demuestra que no exista una alternativa en la OCA.

## Laboratorio optativo

```bash
odoo-dev scaffold example_items -v 19
odoo-dev review example_items -v 19 --strict
odoo-dev test example_items -v 19
odoo-dev test example_items -v 19 --run
```

El tercer comando muestra el plan sin ejecutar Docker. El cuarto ejecuta
Python del addon y requiere código e imágenes locales de confianza. Para
dependencias propias repetir `--dependency ruta/al/addon`. Usar un motor
Docker local dedicado. Se consulta el socket local estándar o el de Docker
Desktop. La herramienta usa imágenes ya disponibles `odoo:<serie>.0` y
`postgres:17-alpine` y registra sus identificadores. No descarga imágenes,
ejecuta Compose del proyecto ni usa bases existentes.

Cada prueba usa una copia de los addons sin archivos ocultos, una red interna,
un rol limitado y credenciales temporales. Odoo se ejecuta sin root, sin
capacidades adicionales, con raíz de solo lectura y sin puertos publicados.
Se limita cada contenedor a 2 GiB y 256 procesos. La ejecución comprueba
instalación y actualización del mismo código sobre la base temporal, con
un límite de cinco minutos por etapa. Se exige evidencia de serie, salida
correcta y pruebas ejecutadas. Un formato de log desconocido produce error.
El informe incluye el identificador del laboratorio. Al terminar se eliminan
sus contenedores, red y volúmenes incluso ante fallos controlados. Si se
interrumpe el daemon o se mata el proceso, revisar los recursos de ese ID.

La combinación probada aquí fue Odoo 19 y PostgreSQL 17. La disponibilidad,
dependencias externas y formato de log deben validarse en otras series.
No sustituye una migración con una versión anterior, entornos Enterprise
personalizados, pruebas de carga, ni la [auditoría previa al despliegue](../skills/core/odoo_linting_cicd/references/security-gates.md).
