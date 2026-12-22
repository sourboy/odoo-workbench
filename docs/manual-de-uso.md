# Manual de uso de Odoo Workbench (Odoo Dev)

Imagina que tu equipo necesita una pantalla de cobranza. Antes de crear otro
módulo, quieres saber qué ofrece Odoo, qué vista conviene heredar y cómo
comprobar que el cambio respeta permisos y reportes. Este manual recorre ese
ejemplo desde la primera consulta hasta la revisión del cambio.

**Si ya tienes Odoo Workbench instalado**, empieza en la primera sección. Puedes usar
`odoo-workbench` o su alias `odoo-dev` en la terminal, abrir el panel visual Owl 3
(`odoo-workbench panel . --serve`) o pedirle a tu IA que ejecute el mismo recorrido.
Los ejemplos utilizan Odoo 19 y una terminal de macOS o Linux. Cambia la serie por la real.

| Quiero… | Ir a |
| --- | --- |
| Comprobar que funciona | [Primera consulta](#primera-consulta) |
| Trabajar desde un chat | [Usar Odoo Dev con tu IA](#usar-odoo-dev-con-tu-ia) |
| Preparar otro equipo | [Instalar y registrar fuentes](#instalar-y-registrar-fuentes) |
| Decidir entre reutilizar y crear | [Planificar el cambio](#planificar-el-cambio) |
| Practicar sin tocar mi proyecto | [Crear un módulo de prueba](#crear-un-módulo-de-prueba) |
| Elegir menús, vistas y widgets | [Diseñar la interfaz](#diseñar-la-interfaz) |
| Resolver un fallo o migrar | [Diagnóstico, volumen y migraciones](#diagnóstico-volumen-y-migraciones) |
| Evitar romper otros módulos | [Revisar antes de entregar](#revisar-antes-de-entregar) |
| Empaquetar y desplegar a producción | [Empaquetar y entregar a producción](#empaquetar-y-entregar-a-producción) |
| Conservar una lección sin mezclar versiones | [Documentar y consultar casos](#documentar-y-consultar-casos) |
| Actualizar todas mis IA | [Actualizar y reconectar](#actualizar-y-reconectar) |
| Entender un error | [Resolver problemas](#resolver-problemas) |

## Primera consulta

Escribe **`odoo-workbench`** (o `odoo-dev`) en una terminal interactiva. Textual abre el escritorio con teclado, ratón y un flujo progresivo donde cada paso encadena al siguiente:

- **Perfiles técnicos (`Junior`, `Semisenior`, `Senior`) — 6 etapas limpias:**
  1. **Proyecto** — estado integral del proyecto y entorno local (Docker/PG), panel visual web o cambiar de proyecto.
  2. **Construir** — crear módulo guiado, diseñar o revisar sitio web *(+ grafo de dependencias en Senior)*.
  3. **Revisar** — revisión integral en un solo paso (`check`: código + XML + seguridad + estilo), revisión rápida incremental *(+ comparar versiones en Semi/Senior)*.
  4. **Probar** — estado de pruebas en 5 niveles o ejecución aislada en Odoo (Docker).
  5. **Entregar** — análisis de riesgos de entrega y exportación del paquete de producción (`.tar.gz + .env`).
  6. **Asistente** — asistente local con guías verificadas, manual rápido e historial.
- **Perfil `Sin programación` — 5 acciones directas sin submenús:**
  `1 Estado del proyecto` · `2 Pedir mejora o diseño web` · `3 ¿Está listo para entregar?` · `4 Abrir panel visual` · `5 Preguntar al asistente`.

**Atajos permanentes:** `Ctrl+N` (o escribir `n` + Enter) ejecuta el siguiente paso sugerido · `Ctrl+P` cambia de proyecto · `Ctrl+L` cambia tu nivel de experiencia · `Ctrl+T` alterna el tema visual · `/` busca cualquier acción por nombre (ej. `/exportar`, `/fuentes`, `/historial`) · `Esc` vuelve al inicio · `Ctrl+Q` sale.

Usa `odoo-workbench tui` para abrir Textual explícitamente. `odoo-workbench menu` mantiene el menú clásico de sesión, también disponible con `ODOO_WORKBENCH_UI=classic`, `TERM=dumb` o `NO_COLOR`. Las salidas redirigidas y los comandos directos no abren el escritorio. El análisis de archivos no ejecuta pruebas ni autoriza entregas.

### Preferencias, acciones y acceso

Al entrar, Workbench intenta reconocer la carpeta actual. Si no puede identificarla, pulsa **`Ctrl+P`** (o entra en `1 Proyecto → Cambiar proyecto`) para elegir un proyecto reciente o una carpeta nueva. Antes de crear un módulo, ejecutar Docker o exportar a producción, verifica la ruta, la versión y el resumen: solo **`1`** o una selección explícita confirma; Enter vacío cancela.

Los ajustes, el índice incremental y las últimas 500 operaciones con métricas breves se guardan en `~/.config/odoo-workbench/session.db` (SQLite local sin cifrado propio). El historial no guarda el contenido de consultas ni el código de los módulos. Para empezar de cero, cierra la aplicación y mueve esa base a otra carpeta privada.

| Etapa / Atajo | Qué resuelve |
| --- | --- |
| `1 Proyecto` · `Ctrl+P` | Combina el estado del proyecto con el monitor local (Odoo, Docker Compose, PostgreSQL y disco), abre el panel Owl 3 y cambia el proyecto activo. |
| `2 Construir` | Crea módulos paso a paso (con vista previa), diseña/audita sitios web y en Senior muestra el grafo de dependencias. |
| `3 Revisar` | Ejecuta la revisión integral (`check`: manifiestos, XML, seguridad y estilo OCA), la revisión incremental por huella de módulo y, en Semi/Senior, la comparación contra una copia anterior. |
| `4 Probar` | Distingue los 5 estados reales de pruebas (ausentes, descubrimiento pendiente, importación detectada, ejecutadas con errores o superadas) y lanza el laboratorio desechable en Docker. |
| `5 Entregar` | Evalúa riesgos y bloqueos de entrega (si faltan fuentes de Odoo, sugiere cargarlas directo con `Ctrl+N`/`n`) y exporta el paquete de producción Multi-stage (`.tar.gz + .env`). |
| `6 Asistente` · `/` | Responde con reglas, cuestionamiento, guías y conocimiento local verificado (`odoo-workbench learn`); opcionalmente usa Ollama local si defines `ODOO_WORKBENCH_ASSISTANT=ollama`. Con `/` accedes además a utilidades ocasionales (`/fuentes`, `/actualizaciones`, `/extensiones`). |

`ODOO_WORKBENCH_ROLE` controla los permisos reales en TUI y CLI:
`reader` bloquea toda escritura (`Exit 4`), `developer` (predeterminado) permite crear módulos, probar en Docker y exportar con confirmación, y `maintainer` añade la sincronización de guías gestionadas y extensiones locales. Cambiar el nivel visual (`Ctrl+L`) nunca concede permisos.

### Añadir una extensión local

Guarda una receta declarativa en `~/.config/odoo-workbench/extensions/ventas.json` (sin datos sensibles):

```json
{"label":"Plan de ventas","version":"1.0.0","action":"plan","task":"Mejorar ventas"}
```

Las acciones admitidas son `plan`, `web` y `search`. Desde el rol `maintainer`, busca `/actualizaciones` en la TUI, comprueba la vista previa y confirma con `1`; después búscala con `/extensiones`. No se ejecutan scripts arbitrarios desde extensiones.

### Consultar una duda sin salir de la terminal

```bash
odoo-dev --version
odoo-dev --help
odoo-dev help workspace init
odoo-dev help analyze
odoo-dev docs
odoo-dev docs 6
odoo-dev docs vistas
odoo-dev docs migraciones
odoo-dev docs todo | less
```

El índice acepta números, títulos y palabras clave. Si aparecen varios
capítulos, selecciona uno con su número. La copia local funciona sin conexión.
Las capturas están en la edición web. Para ver opciones de un comando
también puedes escribir `odoo-dev analyze --help`.

### Leer resultados y automatizar

La consola adapta las columnas al ancho disponible y respeta `NO_COLOR`.
Al esperar más de medio segundo en una terminal con color aparece un indicador
de actividad. Los asistentes que esperan tu respuesta y la salida de máquina lo omiten.
Pon las opciones después del comando y usa un solo formato.

| Objetivo | Opción | Qué recibes |
| --- | --- | --- |
| Leer en consola o guardar texto | `--format human` o `--text` | Resumen, prioridades y ejemplos legibles |
| Automatizar CI y conservar evidencia | `--format json` o `--json` | Respuesta original de la operación en una línea |
| Decidir la siguiente comprobación | `--format compact` | JSON reducido con motivos para detenerse y consultas sugeridas |
| Usar un agente que entienda TOON | `--format toon` | Los datos del resumen en otra sintaxis, útil en tablas repetitivas |

`--full` amplía `plan` con etapas y evidencia, e `inspect` con modelos y vistas.
Combínalo con `--json` para conservar todo. Para consultar opciones de forma
estructurada, usa `odoo-dev help analyze --json`.

```bash
odoo-dev plan "Reporte contable con ClickHouse" -v 19 --operation report --record-count 1000000 --format compact
odoo-dev scaffold ./mi_modulo -v 19 --dry-run --text
odoo-dev setup --no-input --json
```

El primer ejemplo selecciona el flujo de alto volumen. Lee `challenge` y contrasta
la serie de los antecedentes. El segundo enumera archivos sin crear el módulo.
`--no-input` omite los asistentes. Las órdenes de escritura explícitas siguen
vigentes, por eso conviene empezar con `--dry-run`. La simulación omite
`--run`, registros, exportaciones, recibos, Graphify y peticiones de Context7.
Una simulación de `gate` permanece bloqueada aunque existan evidencias válidas.

`next_actions` contiene listas de argumentos para consultas opcionales.
Comprueba su alcance antes de usarlas y nunca las pegues en un intérprete de
comandos como texto ejecutable. `stop_reasons` explica los límites. Por ejemplo,
`confirm_series` exige confirmar la serie, `tests_pending` indica que faltan
pruebas y `release_blocked` impide entregar. Si hay `omitted`, consulta el
informe de lectura con `--json` antes de decidir. Los formatos compactos
pueden incluir nombres de modelos, rutas y otros datos locales. Trátalos como
información privada.

Los diagnósticos humanos se escriben en el canal de errores. En formatos de
máquina el fallo forma parte de la respuesta estructurada por la salida
estándar, sin colores. Comprueba el código de salida además de leer el informe.

```bash
odoo-dev plan "Reporte de ventas" -v 19 --full --text | less
odoo-dev plan "Reporte de ventas" -v 19 --json
```

El código de salida **0** indica que la consulta o vista previa terminó correctamente.
El **1** indica un control fallido o bloqueo de calidad/seguridad (`BLOCKED`).
El **2** indica un problema en los argumentos (`USAGE`).
El **3** indica un requisito faltante del entorno (`ENVIRONMENT`, por ejemplo Docker o fuentes).
El **4** indica permiso denegado (`DENIED`, por ejemplo `ODOO_WORKBENCH_ROLE=reader` intentando escribir).
Escribe las opciones largas completas. Por ejemplo, `test` solo prepara el plan hasta que añades `--run`, y `ship` muestra vista previa hasta que añades `--apply`.

### Comprobar la instalación

Abre una terminal. Estas tres consultas se pueden ejecutar desde cualquier
carpeta si el comando está en tu PATH. No instalan addons ni acceden a PostgreSQL.

```bash
odoo-dev doctor --json
odoo-dev sources
odoo-dev ux "cobranza de facturas" -v 19
```

1. En `doctor`, busca `ok: true`, una lista de errores vacía y `operations: 32`
   para esta edición (`31` clásicas + `odoo_check`). `adapters_installed` indica si están disponibles MCP y el
   laboratorio Docker. La CLI básica funciona por separado.
2. En `sources`, confirma que la versión que usas apunta a tu copia del código
   fuente. Puedes consultar el catálogo aunque te falten otras series.
3. En `ux`, busca la vista de lista, el saldo, la moneda y el vencimiento. Para
   este ejemplo en 19, la referencia es `account.view_invoice_tree` del modelo
   `account.move`. Los widgets propuestos son `badge`, `monetary` y
   `remaining_days`. El sufijo histórico del identificador no determina la
   etiqueta XML que usa la vista.

**Cómo leer el resultado.** El catálogo aconseja una distribución. Para contrastar
la referencia con tu copia local añade `--local`. Para ver las rutas y huellas
de archivos añade `--json`. Comprueba después la vista efectiva en tu instancia
de Odoo, porque otros módulos pueden haberla heredado.

## Usar Odoo Dev con tu IA

La **CLI** es el comando `odoo-workbench` (alias `odoo-dev`). La **skill** explica al asistente cuándo
usarlo. El **MCP** permite que un cliente compatible consulte las 32 operaciones
de lectura. Elige la vía que tenga disponible la IA. Repetir la misma consulta
por varias vías consume contexto sin aportar otra comprobación.

### Instalar la skill de entrada

Si ya usas los enlaces de `scripts/link-agents.sh`, basta con actualizar el
proyecto y sus dependencias. `linked` indica que el asistente apunta al original.
En una instalación independiente, elige un destino. Usa `--local` desde la
raíz del proyecto si quieres limitar el alcance a ese equipo de trabajo.

```bash
odoo-dev install --detected --dry-run
odoo-dev install --detected --yes
odoo-dev install --skills --agent kiro --local --dry-run
odoo-dev update --dry-run
odoo-dev update --apply
```

`--detected` revisa qué asistentes están presentes en tu equipo y muestra las rutas
antes de copiar nada (`--yes` confirma). `odoo-dev update` sincroniza únicamente
las copias gestionadas sin ediciones propias (`--apply` aplica los cambios).
Si el archivo tiene ediciones propias, se conserva y se informa el conflicto.
Para comparar el contenido abre `odoo-dev instructions`. El instalador solo
copia la guía de entrada con su huella de integridad. No cambia permisos del
agente ni instala un servidor MCP. La CLI debe estar en el PATH del asistente.

### Preferencias por proyecto (`odoo-dev init`)

Para no repetir `-v` ni el flujo en cada consulta dentro de un repositorio Odoo,
guarda un perfil portátil en la raíz del proyecto:

```bash
odoo-dev init . -v 19 --workflow auto --dry-run
odoo-dev init . -v 19 --workflow bigdata
```

Esto crea `.odoo-dev-project.json` (solo `schema`, `series`, `workflow` y `steps`,
sin rutas locales ni secretos). Un `-v` explícito o `--no-project` siempre tienen
prioridad, y el control de entrega `gate` jamás hereda la serie de este archivo.

| Valor de `--agent` | Perfil del usuario | Con `--local` |
| --- | --- | --- |
| `agents` o `codex` | `~/.agents/skills` | `.agents/skills` |
| `kiro` | `~/.kiro/skills` | `.kiro/skills` |
| `claude` | `~/.claude/skills` | `.claude/skills` |
| `antigravity` | `~/.gemini/config/skills` | `.agents/skills` |
| `copilot` | `~/.copilot/skills` | `.github/skills` |

Cada destino contiene `odoo-dev/SKILL.md`. Elige una ubicación por alcance.
[Antigravity](https://antigravity.google/docs/skills/) admite además la ruta
global anterior. Revisa si ya tienes un enlace allí antes de crear una copia.
[Codex](https://developers.openai.com/codex/skills/) y [Copilot](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills)
pueden usar la carpeta compartida. [Kiro CLI](https://kiro.dev/docs/skills/)
también la consulta desde la versión 3.7.1. Si existe la misma skill en
`.kiro/skills`, tiene prioridad en ese alcance. Revisa los recursos habilitados
si usas un agente personalizado. Abre una sesión nueva para comprobar la carga.

### Comprueba la conexión una vez

Pega esta petición en una conversación nueva del cliente que quieras verificar.

> Comprueba si puedes usar Odoo Dev. Si tienes MCP, identifica el servidor
> odoo-skills y llama a get_development_blueprint con task «facturas»,
> odoo_version «20», view_type «list», widget «relative_date» y field_type
> «date». Devuélveme el nombre de la herramienta, el identificador de la vista
> y el estado del widget. Si solo tienes terminal, ejecuta la consulta CLI
> equivalente e indica que usaste la terminal. Si no tienes acceso, dímelo.

Con esta edición deberías recibir `account.view_invoice_tree` y
`source_reviewed`. Este ejemplo de 20 consulta el catálogo. No requiere tener
el servidor de Odoo 20 instalado. La consulta equivalente es la siguiente.

```bash
odoo-dev ux "facturas" -v 20 --view list --widget relative_date --field-type date --json
```

En el panel MCP comprueba que el cliente tenga **32 herramientas habilitadas** para
`odoo-skills`. El resultado local de `doctor` cuenta las operaciones del motor.
Una conversación abierta puede tener otro inventario. Evita que la IA afirme
haber usado MCP si la consulta llegó por terminal.

Para comprobar la lógica que cargó tu IA, pídele que llame a
`get_development_blueprint` para un informe de cobranza en 19 y que muestre
`challenge.counterexample`. Si la CLI devuelve ese campo y el cliente solo
muestra las herramientas anteriores sin el campo o sin `odoo_check`, reconecta su servidor MCP y abre
una sesión nueva.

### Pídele un trabajo real

> Trabaja con Odoo Dev sobre Odoo 19. Quiero que el equipo de cobranza vea
> facturas vencidas, importe pendiente y moneda. Inspecciona primero nuestros
> addons. Comprueba si basta un filtro o una vista heredada y revisa candidatos
> de la OCA. Dime qué modelo, acción y vista existen en mi versión. Propón la
> distribución para escritorio y móvil. Antes de editar, explícame el riesgo,
> qué reportes podrían cambiar y cómo probarías permisos y multiempresa.

Para una segunda fase, cuando hayas elegido la solución, puedes pedir lo siguiente.

> Implementa el cambio acordado en el addon propio. Conserva los permisos y la
> lógica nativa. Añade una prueba de regresión, revisa los consumidores y
> ejecuta preflight contra el commit de partida. Enumera archivos cambiados,
> pruebas ejecutadas, pruebas pendientes y bloqueos. No despliegues.

Para gastar menos contexto, empieza por `plan`, solicita una sección concreta
con `get_skill_section` y pide `--full` solo si necesitas más detalle. Un chat
sin acceso local puede trabajar con una salida anonimizada. No pegues tokens,
datos de clientes, contraseñas ni volcados de producción.

### Usar la terminal sin IDE con IA (puente opcional a Ollama local)

Si trabajas desde la terminal sin un asistente externo y tienes [Ollama](https://ollama.com/)
en tu equipo, puedes pedir sugerencias fundamentadas en las skills verificadas:

```bash
ollama pull qwen2.5-coder:3b
odoo-dev ask "¿Cómo agrego un campo calculado sin frenar las escrituras?" -v 19
odoo-dev ask "¿Cómo heredo una vista lista?" -v 19 --dry-run
```

`odoo-dev ask` solo acepta direcciones de loopback (`127.0.0.1`, `localhost` o `::1`),
nunca envía secretos ni archivos privados y marca siempre la respuesta como
orientativa (`runtime_validation: not-run`). Puedes cambiar el modelo con `--model`
o `ODOO_DEV_OLLAMA_MODEL`. Si Ollama no está activo, devuelve igualmente las skills
relevantes para consultarlas directamente.

### Inspeccionar una instancia Odoo viva en solo lectura (`odoo-dev probe`)

Antes de heredar un modelo o escribir un XPath, puedes consultar los campos y la
arquitectura XML real en tu instancia de desarrollo o staging sin guardar
contraseñas en disco:

```bash
export ODOO_API_KEY="tu_api_key_local"
odoo-dev probe profile add dev19 --url http://127.0.0.1:8069 --db tienda_19_dev --token-env ODOO_API_KEY
odoo-dev probe check --profile dev19
odoo-dev probe fields sale.order --profile dev19 --filter partner
odoo-dev probe view sale.order --type form --profile dev19
odoo-dev probe modules --profile dev19 --filter account
```

`probe` selecciona automáticamente **JSON-2 REST** en Odoo 19+ y **XML-RPC** en
15–18 (con `--login`), exige **HTTPS** en servidores remotos (HTTP solo en
loopback) y bloquea cualquier operación de escritura (`create`/`write`/`unlink`).

## Instalar y registrar fuentes

### En un equipo nuevo

Desde la carpeta que contiene el `pyproject.toml` de Odoo Dev, con Python 3.10+
y `uv` disponibles, ejecuta lo siguiente una sola vez.

```bash
uv sync --locked --extra mcp --extra lab
source .venv/bin/activate
odoo-dev setup
```

El asistente muestra versiones disponibles y faltantes. Pulsa Enter para
conservarlas o indica una carpeta con el código fuente. Después elige el flujo
de trabajo. Si prefieres usar solo la CLI, sigue la
[instalación mínima del README](../README.md#empezar-desde-la-terminal).

### Empezar desde cero en Windows, macOS o Linux (Docker o fuentes)

Si todavía no tienes el código fuente de Odoo ni PostgreSQL instalado en tu equipo,
puedes levantar un entorno local aislado y endurecido con **Docker Compose** en
Windows (PowerShell), macOS o Linux:

```bash
mkdir mi_tienda && cd mi_tienda
odoo-dev workspace init . -v 18 --docker --preview
odoo-dev workspace init . -v 18 --docker
```

Si prefieres centralizar todos tus proyectos en `~/OdooProjects/<nombre>-<serie>`
(o en otra raíz con `--home`), pasa un nombre técnico en lugar de `.`
(`odoo-dev workspace init tienda -v 18 --docker`).

Y si manejas muchos clientes, versiones, Enterprise y módulos propios reutilizables,
puedes activar opcionalmente el **Hub multi-proyecto de Arquitecto** (ambas opciones
conviven; siempre puedes usar `.` o `--no-hub` para proyectos sueltos):

```bash
odoo-dev workspace hub init ~/Odoo --preview
odoo-dev workspace hub init ~/Odoo
odoo-dev workspace hub status
odoo-dev workspace init cliente_norte -v 19 --docker --with-shared --use-oca reporting-engine --preview
```

En ambos modos, una vez generadas las carpetas el usuario recibe **`AMBIENTE.md`**
(el mapa local vivo de cómo quedó repartido su ambiente completo o su mono-ambiente,
con URL, BD y orden de carga `addons_path`, excluido de Git y actualizado al ejecutar
`workspace refresh .`), además de `AGENTS.md`, `.odoo-dev-project.json` y `docs/`
(`context.md`, `architecture.md`, `requirements.md`) listos para orientar a cualquier
agente de IA sin exponer rutas personales ni secretos.

Esto crea `compose.yaml` (`user: odoo`, `cap_drop: [ALL]`, `read_only: true`,
`no-new-privileges`, puerto solo en `127.0.0.1`, rol PostgreSQL sin superusuario y
secretos aleatorios en `.secrets/` fuera de Git) junto con el lanzador `./odoo-local`
(macOS/Linux) o `./odoo-local.ps1` (Windows PowerShell) con las acciones `init`,
`start`, `stop`, `logs` y `test <addon>`. Si prefieres trabajar desde fuentes locales
con `.venv` y PostgreSQL, omite `--docker` y consulta `odoo-dev workspace guide`.

Para que la CLI y la skill breve sigan disponibles al cambiar de proyecto, con
la instalación editable en `.venv` puedes ejecutar desde Odoo Dev lo siguiente.

```bash
bash scripts/link-agents.sh
```

El script crea enlaces en `~/.local/bin` y `~/.agents/skills`. También usa las
carpetas de Claude Code y Copilot si existen. Se detiene ante un destino
distinto. Comprueba que `~/.local/bin` esté en tu PATH. Este paso no configura
todos los servidores MCP de los editores.

### Conecta un cliente MCP

Ejecuta `odoo-skills-mcp setup all` para ver los ejemplos que incluye el
asistente. En clientes con configuración manual, crea una entrada local
llamada `odoo-skills`, de transporte `stdio`, con la ruta absoluta devuelta por
`command -v odoo-skills-mcp` dentro del entorno activado. Deja los argumentos
vacíos. Conserva las demás entradas y los permisos. Consulta los
[formatos por cliente](../README.md#client-configuration-examples).

### Registra el código de Odoo

Usa la carpeta de la distribución completa o su directorio padre. Sustituye
`/ruta/Odoo` por la ruta real. Primero previsualiza y después registra.

```bash
odoo-dev sources /ruta/Odoo
odoo-dev sources /ruta/Odoo --register
odoo-dev sources -v 19
odoo-dev verify -v 19 --addon account --model account.move --method action_post --field amount_total
```

La última consulta debe localizar el modelo, el método y el campo con sus
archivos y líneas. Confirma que la revisión coincida con la desplegada. La
versión del manifiesto de un addon es una pista. Comprueba la serie activa en
el servidor. El catálogo cubre 15–20. El asistente de entornos y el complemento
de activación están preparados para 17, 18 y 19.

Si comienzas un proyecto, `odoo-dev workspace init tienda -v 19 --preview`
muestra la estructura propuesta, puerto y base. Quita `--preview` únicamente
para crear ese entorno nuevo. Revisa el
[manual del primer proyecto](../skills/devops/odoo_workspace/references/primer-proyecto.md)
para incorporar Enterprise, OCA y PostgreSQL. Conserva la estructura de los
proyectos existentes.

## Planificar el cambio

En adelante, `./addons` significa el directorio de addons propios del proyecto
de negocio. En un entorno generado puede ser `./addons/custom`. Entra en la
raíz del proyecto y ajusta la ruta antes de ejecutar los comandos.

```bash
odoo-dev inspect ./addons
odoo-dev workflow "Mejorar la cobranza de facturas vencidas"
odoo-dev reuse "facturas vencidas" -v 19
odoo-dev plan "Mejorar la cobranza de facturas vencidas" -v 19
```

Revisa primero si la operación ya existe, si basta una configuración o si
puedes heredar una vista. El índice de la OCA es parcial. Si devuelve
`no_curated_candidate`, continúa buscando en la rama de destino antes de
crear el addon. Verifica dependencias, licencia y funcionamiento con tus datos.

| Flujo | Cuándo usarlo | Qué conviene demostrar |
| --- | --- | --- |
| `feature` | Función o módulo nuevo | Qué falta y qué se reutiliza |
| `fix` | Error reproducible | Prueba que falla antes y pasa después |
| `report` | Informe o exportación | Cifras conciliadas, formato y permisos |
| `bigdata` | Cambios de alto volumen | Memoria, latencia, bloqueos y recuperación |
| `migration` | Cambio de versión | Contratos de origen y destino e integridad de los datos |
| `release` | Preparación de una entrega | Pruebas y auditoría del artefacto que se desplegará |

Puedes elegir otra opción con `--choose` o indicar el orden con `--steps`.
Por ejemplo, `odoo-dev workflow "Informe de ventas" --choose bigdata --save equipo.json`
crea un archivo de preferencias nuevo. Para reutilizarlo, ejecuta
`odoo-dev plan "Informe de ventas" -v 19 --config equipo.json`. Cambiar el flujo
no elimina los controles de seguridad del proceso de entrega.

### Cuestiona la solución antes de escribirla

En `challenge`, busca `question`, comprueba si la respuesta está en el proyecto
y evalúa la alternativa más simple de `alternative`. Usa `counterexample` para
diseñar una prueba que pueda obligarte a cambiar de opinión.

Por ejemplo, si el informe repite importes al haber dos pagos, prepara en una
copia dos facturas de igual saldo, una con un pago y otra con dos. Comprueba
el error con el mismo rol y fecha de corte (`red`), aplica el cambio mínimo
y repite el caso (`green`). Simplifica manteniendo la prueba y verifica los
reportes consumidores (`refactor`). Si el caso no falla, revisa la hipótesis.

> Usa Odoo Dev para contrastar el informe con la acción nativa. Intenta
> demostrar que el total es incorrecto cuando una factura tiene dos pagos.
> No edites todavía. Indica qué mediste, qué queda como hipótesis y qué dato
> podría hacerte cambiar de solución.

## Crear un módulo de prueba

Usa una carpeta temporal para aprender el flujo. El primer comando genera una
carpeta única. Comprueba que se haya creado antes de continuar. El ejercicio
crea una plantilla genérica con contacto, compañía, secuencia, vistas y pruebas.
La lógica de cobranza se diseña aparte.

```bash
demo=$(mktemp -d)
mkdir "$demo/addons"
odoo-workbench new "$demo/addons/demo_cobros" -v 19
odoo-dev validate-addon "$demo/addons/demo_cobros" -v 19 --json
odoo-dev inspect "$demo/addons" --full
odoo-dev review "$demo/addons" -v 19 --strict
odoo-dev style "$demo/addons" -v 19 --strict
odoo-dev test "$demo/addons/demo_cobros" -v 19
```

> **Atajo dentro de un workspace:** si ya estás dentro de un proyecto creado con
> `odoo-workbench workspace init` (o inicializado con `odoo-workbench init . -v 19`),
> basta con escribir `odoo-workbench new demo_cobros` sin indicar `-v`: detecta la serie
> del proyecto y crea el módulo directamente en `addons/custom/demo_cobros`. `new` es el
> alias corto de `scaffold`.

**Qué debes ver.** El inventario detecta un addon. La validación de esta
plantilla revisa 11 archivos. El último comando muestra el plan de instalación
y actualización en Docker. `runtime_validation: not-run` significa que todavía
no se ejecutaron las pruebas de Odoo. Si tienes Docker disponible y autorizas
ejecutar ese código de confianza en contenedores temporales, añade `--run`
al comando `test`. Mantén abierta la misma terminal para conservar `$demo`.

La plantilla evita sobrescribir una carpeta existente. Para modificar un
addon, empieza por `inspect` y trabaja en el código existente. La creación de
la carpeta por sí sola no instala nada en la base del ERP.

## Diseñar la interfaz

Selecciona la vista según la decisión que toma el usuario. Para contrastar la
primera consulta con los archivos instalados necesitas la fuente de 19 registrada.

```bash
odoo-dev ux "cobranza de facturas" -v 19 --view list --local
odoo-dev ux "account.move.line" -v 19 --view list
odoo-dev ux "oportunidades de CRM" -v 18 --view kanban
odoo-dev ux "ventas" -v 17 --view form
odoo-dev ux "informe de inventario" -v 19 --view pivot
```

| Tarea | Qué debería destacar |
| --- | --- |
| Cobranza | Cliente, fecha de vencimiento, saldo en su moneda y estado de pago |
| Apuntes | Fecha, asiento, cuenta, debe y haber contiguos, importe en divisa separado |
| CRM | Etapa, oportunidad, responsable y próxima actividad |
| Ventas | Cliente y vigencia, líneas, totales y acción permitida según estado |
| Informe | Periodo, unidad, medida agregada y paso al detalle autorizado |

### Un error que conviene detectar antes de programar

```bash
odoo-dev ux "facturas" -v 18 --view list --widget monetary --field-type integer
odoo-dev ux "facturas" -v 19 --view list --widget monetary --field-type integer
```

La primera consulta **debe devolver estado 1** por incompatibilidad en la
fuente revisada de 18. Ejecuta la segunda por separado. La de 19 acepta el
tipo. Comprueba además moneda, redondeo y permisos. Para importes contables,
elige el tipo del campo por su significado, no para silenciar una advertencia.

| Resultado | Interpretación |
| --- | --- |
| `source_reviewed` | El catálogo tiene una referencia de la serie. |
| `local_match` | Los archivos contrastados coinciden con la referencia. |
| `verify_local` | La copia difiere o falta un archivo. Revisa el registro y la vista instalada. |
| `type_mismatch` | El tipo del campo no figura entre los compatibles de esa serie. |
| `not_in_catalog` | Investiga el addon proveedor y sus assets antes de decidir. |

### Aspecto de la plantilla en Odoo 19

Estas capturas proceden del ejercicio de interfaz con datos ficticios y el
nombre técnico `demo_ux`. Observa la referencia asignada después de guardar
y cómo los dos grupos se apilan en una pantalla estrecha.

![Formulario de prueba de Odoo 19 en escritorio](media/odoo-dev-formulario-19.png)

![El mismo registro de prueba a 390 píxeles de ancho](media/odoo-dev-movil-19.png)

Prueba el recorrido completo con una cuenta operativa. Entra desde el menú,
crea, guarda, vuelve a abrir y busca el registro. Prueba permisos reducidos,
teclado, pantalla estrecha y listas vacías. En la primera prueba de esta
plantilla el servidor aceptaba la creación, pero el navegador exigía la
referencia antes de enviarla. Esa diferencia explica por qué hacen falta ambas
pruebas. Consulta la [matriz de widgets por serie](../skills/views/odoo_user_experience/references/widgets-por-version.md).

### Sitio web y portal con estilo empresarial

Cuando la tarea menciona sitio web, landing, página de inicio, tema, snippets o
portal, `odoo-dev ux` añade un bloque **Sitio web** que remite a
`views/odoo_website_design`. La skill aporta un sistema de diseño propio para
Odoo 17–19, montado sobre QWeb, Bootstrap y snippets: paleta en
`$o-color-palettes`, botones y radios en `$o-website-values-palettes`,
distribuciones con snippets disponibles en cada serie y foco visible acotado a
`#wrapwrap`. El editor web sigue pudiendo cambiar colores y fuentes.

```bash
odoo-dev ux "landing del sitio web para ventas" -v 18
python3 skills/views/odoo_website_design/scripts/audit_website.py ruta/al/website_addon
python3 skills/views/odoo_website_design/scripts/audit_website.py pagina_guardada.html --no-info
```

El auditor es estático. Marca con **ERROR** el contraste insuficiente entre colores
de la paleta y el contorno de foco eliminado sin alternativa. Avisa de imágenes
sin `alt`, saltos de título, colores fijos en `style`, manejadores `on*` y
recursos de terceros. No renderiza la página, no ve el contenido guardado en la base
y no sustituye una prueba con teclado, móvil y usuarios. Consulta las
[distribuciones empresariales](../skills/views/odoo_website_design/references/distribuciones.md)
y el [tema listo para copiar](../skills/views/odoo_website_design/references/tema-website.md).

#### Resultado en Odoo 19

Página de prueba con datos ficticios: secciones propias más tres snippets nativos
(`s_comparisons`, `s_faq_collapse`, `s_call_to_action`), instalada en dos bases
`19.0+e`. La primera usa la paleta por defecto; la segunda añade el addon generado con
los bloques de `tema-website.md`. El SCSS compila sin errores y no hay errores de
consola.

![Página con la paleta por defecto de Odoo 19](media/odoo-dev-website-antes-19.png)

![La misma página con el preset empresarial](media/odoo-dev-website-despues-19.png)

Foco con teclado (Tab) en el botón principal y en la banda oscura. Sin el preset, el
botón del primer bloque no muestra indicador y el de la banda oscura apenas se ve; con
el preset hay un contorno de 2 px que cambia de color según el fondo.

![Foco con la paleta por defecto](media/odoo-dev-website-foco-antes-19.png)

![Foco con el preset](media/odoo-dev-website-foco-despues-19.png)

A 390 px la página no desborda. La primera versión sí lo hacía por `row g-5` y por una
tabla sin `.table-responsive`; el auditor detecta ahora ambos casos.

![Primer bloque a 390 píxeles con el preset](media/odoo-dev-website-movil-19.png)

## Diagnóstico, volumen y migraciones

En `plan` y `debug` revisa `case_checks`. Si aparece un caso, empieza por su
prueba propuesta y verifica la serie. `origin_series` indica si el antecedente
procede de Odoo 18, de Odoo 19 o de una integración sin serie confirmada
(`null`). `different_series` avisa si las series difieren o falta alguna.
Una coincidencia solo orienta la investigación.

```bash
odoo-dev debug "El computado queda obsoleto al borrar con set null" -v 19 --json
odoo-dev read devops/odoo_debugging --reference diagnostico-19.md -v 19
```

Busca `unlink-compute` para comparar qué ocurre al vaciar el enlace y al
borrar el registro relacionado. También puedes consultar [lotes y conciliación](../skills/devops/odoo_debugging/references/lotes-y-conciliacion.md)
y el [piloto de volumen y ClickHouse](p1-casos-volumen.md). Los ejemplos son
ficticios. El diagnóstico funciona sin acceso a notas privadas.

### La actualización agota la memoria

```bash
odoo-dev debug "Error de memoria al actualizar un campo calculado almacenado" -v 19
odoo-dev risk ./addons -v 19 --record-count 20000000 --strict
```

El número es una estimación que introduces tú. La herramienta no cuenta filas
en producción. Identifica qué dependencias disparan el cálculo y cuántas filas
afecta cada escritura. Reproduce el fallo en una copia aislada, mide memoria,
tiempo y bloqueos. Ensaya lotes reanudables y una restauración antes de
considerar el cambio. Guarda una prueba de regresión con datos anonimizados.

### El informe necesita ClickHouse

```bash
odoo-dev plan "Reporte contable con ClickHouse" -v 19 --operation report --record-count 20000000 --full
odoo-dev search "ClickHouse" -v 19
```

Compara primero una agregación acotada con el presupuesto de respuesta.
Si necesitas una réplica analítica, define el periodo, la moneda y el estado
contable. Concilia con Odoo, muestra la última actualización y limita el detalle
por compañía y permisos. La consulta genera recomendaciones. No sincroniza datos.

### Migrar de 17 a 19

Registra las dos fuentes y conserva dos copias del addon o del conjunto de
addons. Sustituye las rutas por las tuyas antes de ejecutar el segundo comando.

```bash
odoo-dev verify -v 19 --from-version 17 --model res.partner --method name_get
odoo-dev verify ./addons-19 -v 19 --before ./addons-17 --from-version 17 --json
```

Una API ausente en destino es un hallazgo que debes revisar. Comprueba también
los módulos que la consumen, las vistas heredadas y los informes afectados.

## Revisar antes de entregar

Para obtener una revisión por área puedes pedirle esto a tu IA.

> Usa Odoo Dev en la versión del proyecto. Compara con la revisión anterior.
> Ordena los hallazgos por riesgo y aplica la skill indicada en cada acción.
> Identifica qué otros módulos o reportes dependen del cambio. Separa los
> fallos reproducidos de los riesgos y dime qué falta probar. Trabaja en local.

```bash
# Revisión unificada en un solo paso (manifiestos, XML, seguridad, estilo e impacto opcional)
odoo-workbench check ./addons -v 19 --since HEAD --strict

# Análisis detallado y vista por área
odoo-workbench analyze ./addons -v 19 --before ./anterior
```

Este comando incluye las comprobaciones de `preflight`. Si estás diseñando,
usa `odoo-dev design "Reporte mensual XLSX" -v 19`. Cada etapa devuelve su skill,
criterio de aceptación y evidencia esperada. La [guía por área](p0-ingenieria.md)
explica cómo explorar el mapa, guardar una nota anónima en Obsidian y consultar
documentación pública con Context7 cuando lo elijas.


Desde el repositorio de tus addons, antes de confirmar cambios, usa el commit
de partida. Si la rama ya tiene commits, sustituye `HEAD` por el SHA anterior
al primer cambio. Sin Git puedes comparar con `--before RUTA_ANTERIOR` en
lugar de `--base HEAD`.

```bash
odoo-dev review ./addons -v 19 --strict
odoo-dev impact ./addons -v 19 --base HEAD --strict
odoo-dev preflight ./addons -v 19 --base HEAD --json
```

1. Revisa los errores, las referencias sin comprobar en `unresolved` y cada
   dependencia que quede fuera del directorio analizado.
2. Usa `test_addons` y `reports` para probar también módulos consumidores.
   Una coincidencia estática identifica un candidato a fallo.
3. Si cambia la interfaz, comprueba `ui_files` y aporta evidencia del recorrido
   de usuario para el control `ux`. Si cambia el volumen, adjunta mediciones.

### Ver el estado completo en el navegador (`odoo-dev panel`)

Para mirar de un vistazo cómo está repartido el ambiente y qué falta antes de
entregar, abre el centro visual. Solo muestra datos: no modifica código,
contenedores ni bases de datos.

```bash
odoo-dev panel . --serve --open          # servidor local en http://127.0.0.1:8765/
odoo-dev panel ./addons -v 19 --export panel.html   # HTML offline para abrir con doble clic
```

Funciona en la raíz de un Hub, en un proyecto o mono-ambiente creado con
`workspace init` y en una carpeta de addons suelta. Tiene cinco pestañas: mapa
del ambiente, diagrama DevOps y grafo, seguridad y estilo OCA, tests e i18n por
módulo, y riesgo y entrega.

- El servidor escucha solo en loopback (`127.0.0.1`, `localhost` o `::1`), acepta
  únicamente `GET` y responde `403` a peticiones con otro `Host`.
- El HTML exportado se guarda con permisos `0600`, no carga nada de internet y
  su CSP solo ejecuta sus dos scripts, fijados por hash SHA-256. Solo sobrescribe
  un panel exportado antes; cualquier otro archivo se rechaza.
- El panel puede indicar si existe `.secrets/`, pero nunca lee su contenido ni
  el de `config/local.conf`.
- Los tests se cuentan en el código (`test_*`). La ejecución real sigue en
  `not-run` y la entrega queda bloqueada hasta pasar `./odoo-local test` y
  `odoo-dev gate` en CI.

La interfaz usa un mini-runtime incluido que imita la API de señales de Owl 3
(`signal`, `computed`, `effect`). No es `@odoo/owl`: la librería oficial compila
plantillas con `new Function` y exigiría relajar la CSP.

El aspecto usa los tokens propios de odoo-dev: neutros fríos, acento azul
compartido con el preset de sitio web, espaciado de 4 px y reglas comunes para
botones, pestañas, badges, avisos y tablas. No se descarga nada. El modo claro u
oscuro sigue la preferencia del sistema operativo.

### Seguridad en Docker, controles defensivos y CI/CD

Antes de llevar un módulo o imagen a staging/producción, combina tres capas:

1. **Seguridad del addon (inspirado en Strix):** ejecuta
   `odoo-dev security ./addons -v 19 --strict --json`. Detecta ACL globales de
   escritura, consultas SQL interpoladas en `execute()`, `eval`/`exec`/`shell=True`,
   rutas HTTP públicas o con `csrf=False`, `sudo()` sin justificar, logs sensibles
   y peticiones `requests` sin `timeout`.
2. **Seguridad de Docker Compose:** audita la configuración efectiva antes de
   promover (bloquea etiquetas mutables, `root`, `privileged`, bind mounts,
   puertos de PostgreSQL y secretos en variables de entorno):
   ```bash
   docker compose -f compose.yaml -f compose.prod.yaml config --format json | \
     odoo-dev audit-compose --image "$ODOO_IMAGE" --platform linux/amd64
   ```
   Consulta `odoo-dev read devops/odoo_infrastructure --reference deployment-security.md`
   y el script [audit-release.sh](../skills/core/odoo_linting_cicd/assets/audit-release.sh)
   (que añade escaneo remoto de vulnerabilidades y secretos con Trivy).
3. **Pipeline CI/CD completo:** consulta
   `odoo-dev read core/odoo_linting_cicd --reference cicd-pipeline.md` para la
   plantilla de 4 etapas (PR estático/seguridad → pruebas reales Odoo `-i`/`-u` →
   auditoría Docker/Trivy + validación dinámica aislada → `odoo-dev gate` protegido).
   Para fijar commits de tus repositorios OCA/propios y generar un `Dockerfile`
   reproducible (`USER odoo`, addons en solo lectura y sin secretos), usa:
   `odoo-dev stack init . -v 19` → `odoo-dev stack lock .` → `odoo-dev stack check .` → `odoo-dev stack dockerfile . --dry-run`.
   Para mantenimiento local (actualización `-u` solo de módulos cambiados, auditoría
   `i18n/*.po` y verificación SHA-256 de respaldos BD + filestore), usa
   `odoo-dev maintain upgrade .`, `maintain i18n ./addons --lang es` y `maintain snapshot .`.
   Para mapas de dependencias e informes usa `odoo-dev graph build ./addons -v 19 --graphify`
   y, si deseas documentación pública adicional, añade `--context7` con `CONTEXT7_API_KEY`.
4. Comprueba instalación, actualización, permisos, multiempresa, reportes y
   recuperación en un entorno aislado. Guarda la evidencia del artefacto real.

El campo `acceptance_cases` muestra hasta ocho comprobaciones sugeridas. Cada
una tiene acción, resultado esperado y estado `pending`. Si aparece
`consumer-reports`, abre el reporte afectado y concilia las cifras. Si aparece
`contract-consumers`, reproduce también el flujo del módulo que usa el campo.
Registra el resultado observado por separado. Consulta `required_evidence`
para conocer todos los requisitos de entrega.

**Un resultado `ok: true` de preflight puede coexistir con
`release_status: blocked`.** Significa que pasaron los controles estáticos
aplicables y todavía falta la validación de entrega. El equipo debe configurar
`gate` en su CI protegido. La CLI no despliega por sí sola ni impone ese control
en servidores ajenos. Sigue el [procedimiento de evidencia y entrega](installation-and-delivery.md).

## Empaquetar y entregar a producción

Cuando un proyecto pasa las revisiones y pruebas, puedes empaquetarlo para llevarlo
a un servidor de producción sin arrastrar carpetas de desarrollo, archivos `.git` ni
secretos incrustados. `odoo-workbench ship` (y `odoo-workbench stack export`) funciona
tanto con proyectos creados con `workspace init` como con repositorios existentes
(`addons/custom`, `addons/OCA`, `mnt/addons`, etc.) y autodetecta la serie de Odoo.

```bash
# Vista previa segura (calcula dimensionamiento y puerta de seguridad sin escribir nada)
odoo-workbench ship .

# Exportar paquete real (.tar.gz + .env.production.example)
odoo-workbench ship . --apply

# Exportar con perfil específico, recursos y plantillas opcionales de CI/CD y Kubernetes
odoo-workbench stack export . --profile docker --cpus 4 --ram-gb 8
odoo-workbench stack export . --profile cloud --cpus 4 --ram-gb 8 --pg-ram-gb 8 --with-ci
odoo-workbench stack export . --profile bigdata --cpus 8 --ram-gb 16 --pg-ram-gb 16 --with-k8s
```

### Perfiles de despliegue y dimensionamiento automático

| Perfil | Cuándo usarlo | Qué calcula y configura |
| --- | --- | --- |
| `docker` | Servidor único con Odoo + PostgreSQL en contenedores privados | `odoo.conf` (workers, `limit_memory_*`, `max_cron_threads`, `db_maxconn`) y PostgreSQL 17 (`shared_buffers`, `effective_cache_size`, `work_mem`, `max_connections`) en red privada |
| `cloud` | PostgreSQL gestionado/separado (RDS, Cloud SQL, servidor DB dedicado) | Omite contenedor DB local, exige TLS (`db_sslmode=require`) y dimensiona Odoo y PostgreSQL por separado (`--pg-ram-gb`) |
| `bigdata` | Alto volumen transaccional o analítico **sin forzar ClickHouse** | Tuning agresivo de PostgreSQL 17 (`random_page_cost=1.1`, workers paralelos), soporte opcional de réplica (`ODOO_DB_REPLICA_HOST`) y `--local-db` opcional |

### Seguridad del contenedor y auto-upgrade inteligente

- **Dockerfile Multi-stage (`# syntax=docker/dockerfile:1`):** separa compilación de dependencias Python (`deps-builder`), copia de addons y cálculo de huellas (`addons-stage`) e imagen final (`runtime`) con `USER odoo`, sin compiladores ni secretos en capas.
- **Addons inmutables en `/opt/odoo-addons`:** evita la trampa del volumen anónimo `VOLUME ["/mnt/extra-addons"]` de la imagen oficial de Odoo que mantiene código antiguo al recrear contenedores.
- **Configuración runtime segura (sin `sed`):** `docker/entrypoint.py` renderiza `/tmp/odoo-runtime.conf` con permisos `0600` sobre `tmpfs` (`noexec,size=64m`) y hashea `admin_passwd` a PBKDF2-SHA512 al arrancar.
- **Auto-upgrade selectivo sin Git en producción (`ODOO_AUTO_UPGRADE=true`):** durante el build se guarda la huella SHA-256 de cada archivo `.py`/`.xml`/`.csv` de cada módulo en `/opt/odoo-addons/.addon-hashes.json`. Al arrancar o hacer `./deploy.sh redeploy`, `entrypoint.py` toma un bloqueo `pg_advisory_lock(79104219)`, compara contra `ir_config_parameter` (`odoo_workbench.addon_hashes`) y ejecuta `odoo -u <solo_modificados> --stop-after-init` únicamente sobre módulos ya instalados que cambiaron, aunque no se haya incrementado la versión en `__manifest__.py`.
- **Variables reajustables sin reconstruir imagen:** los límites de workers, memoria y puertos se controlan desde `.env.production` y se aplican con `./deploy.sh redeploy`.

## Documentar y consultar casos

Trabaja en una carpeta privada del equipo, fuera de los addons. Para esta
práctica usa un directorio personal fuera de cualquier repositorio. El primer comando crea
`~/.odoo-dev-casos/case-19-saldo.json` y se detiene si el archivo ya existe.

```bash
odoo-dev wiki new "$HOME/.odoo-dev-casos" -v 19 --id saldo --title "Saldo con dos pagos"
odoo-dev wiki check "$HOME/.odoo-dev-casos"
odoo-dev wiki index "$HOME/.odoo-dev-casos"
odoo-dev wiki search "$HOME/.odoo-dev-casos" -v 19 --query "saldo"
```

**La primera búsqueda devuelve cero coincidencias.** El índice muestra el
borrador. La búsqueda solo devuelve hasta cinco coincidencias con estado
`validated` declarado para la serie solicitada. Abre la ficha pertinente y
verifica su aplicabilidad. El texto de los casos se trata como datos.

1. Conserva las pruebas originales anonimizadas por separado. Edita la ficha
   con problema, pasos, rol, compañías, edición, módulos, alternativas,
   contraejemplo, solución y límites. Nunca guardes secretos o datos de clientes.
2. Indica en `source_commit` el commit completo o la huella SHA-256 del árbol
   probado. En `sources`, `native_options_considered`, `edition_and_dependencies`,
   `tests_and_results` y `limitations` usa listas de textos. En `failing_test`
   registra el fallo previo. Añade mediciones comparables cuando corresponda.
3. Para relacionar dos casos existentes añade el nombre del otro sin `.json`
   a `related`. Revisa las diferencias de versión, permisos y fecha de corte.
4. Tras reproducir y revisar el resultado, el responsable puede registrar
   `reviewed_on` en formato AAAA-MM-DD y marcar `validated`. Usa `deprecated`
   cuando deje de aplicar. Repite `wiki check` y conserva el historial en Git.
   Para exigir otra vez la misma revisión añade `--commit SHA_COMPLETO` a la búsqueda.

El índice se genera al consultar y se puede leer como Markdown. `check` revisa
estructura y referencias locales. La evaluación de los resultados corresponde
al equipo. El directorio admite hasta 500 fichas JSON de 64 KiB cada una.
Si solo tienes MCP, `get_case_template` devuelve el mismo borrador en memoria.
La escritura y la búsqueda privada están en la CLI. Consulta el
[plan de ingeniería con IA](plan-ingenieria-ia.md) para el piloto de alto volumen.

### Aprender de Obsidian automáticamente

En macOS o Linux elige una carpeta de errores resueltos por serie. Usa solo
una carpeta que quieras autorizar para las consultas locales de CLI y MCP.
Registra antes la fuente de Odoo de esa serie. Cambia la ruta del ejemplo.

```bash
odoo-dev learn enable "$HOME/Notas/Odoo19/resueltos" -v 19
odoo-dev learn status
odoo-dev learn sync -v 19
odoo-dev debug "integer out of range en ir.attachment.file_size" -v 19 --json
odoo-dev read devops/odoo_debugging -v 19
```

Al pedir un diagnóstico o plan pertinente, la herramienta vuelve a verificar
la nota y la fuente en memoria. La skill de diagnóstico muestra el conjunto
activo de la serie. Retirar o corregir la nota cambia la consulta siguiente.
`sync` adelanta la comprobación y muestra un resumen. `status` solo consulta
la configuración. Para retirar la autorización ejecuta `odoo-dev learn disable -v 19`.

Formato mínimo de un ejemplo ficticio para guardar fuera del repositorio:

```markdown
---
type: error
status: active
confidence: confirmed
last_verified: 2025-06-10
odoo_version: 19.0
---
## Síntoma
El tamaño de un adjunto da un error de rango.
## Causa
El campo file_size corresponde a una columna int4.
## Corrección
Validar los metadatos antes de escribir el objeto.
```

Usa la fecha de tu verificación y un caso por archivo. Se admiten hasta
500 archivos Markdown directos de 64 KiB. Se excluyen enlaces y subcarpetas.
Se comprueba la serie declarada si existe. El estado puede ser `active` o
`resolved`. Una nota confirmada apenas propone el tema. Se necesita además
el hecho comprobado en la fuente local o el control XML sintético.

En `counts`, `unknown` indica un tema desconocido o ambiguo, `evidence` indica
secciones incompletas y `unconfirmed` una nota sin confirmar. `private` señala
datos potencialmente sensibles. `unverified` indica que falta la comprobación
técnica. Para ampliar la cobertura añade una regla en `learning_rules.py` con
un control positivo y otro negativo, usando solo datos inventados.

Solo persiste la asociación de serie y carpeta en la configuración privada
del usuario. Las notas nunca aportan texto libre al catálogo. Las salidas se
construyen con frases revisadas y pueden revelar el tema técnico del caso.
Evita pegar detalles privados también en consultas, capturas o comentarios.
Los controles locales se mantienen separados de los archivos de Git.

## Actualizar y reconectar

En una instalación editable, mantén una sola copia de Odoo Dev y dirige los
clientes al mismo ejecutable. Si cambias de carpeta, revisa las rutas. Cuando
recibas una revisión nueva del proyecto, conserva tus cambios locales y revisa
la versión elegida antes de actualizar dependencias.

```bash
uv sync --locked --inexact --extra mcp --extra lab
.venv/bin/odoo-dev doctor --json
.venv/bin/odoo-dev update --apply
.venv/bin/odoo-dev tools --json
```

Si distribuyes la aplicación como binario independiente sin requerir Python en el
equipo destino, valida primero los recursos empaquetados con
`python scripts/build_native.py --check` y compila con `make native`.

Ejecuta estos comandos desde la carpeta de Odoo Dev. El catálogo Markdown se
lee al consultar. Los cambios en Python, en los widgets empaquetados o en los
parámetros MCP requieren una conexión nueva. Si instalaste un wheel, reinstala
el paquete actualizado en ese entorno. Repite después la prueba de la primera
sección y la consulta de UX desde cada cliente.

| Cliente | Cómo comprobar la actualización |
| --- | --- |
| Claude Desktop | Cierra y vuelve a abrir la aplicación después de guardar el trabajo. Revisa el servidor local `odoo-skills`. |
| Claude Code | En cada sesión abierta usa `/mcp`, selecciona `odoo-skills` y elige **Reconnect**. |
| Antigravity | En **Plugins → Installed → MCP Servers** abre `odoo-skills` y comprueba el número habilitado. En **Skills & Rules** busca `/odoo-dev`. |
| Antigravity IDE | Comprueba el servidor del propio IDE. Si la sesión conserva herramientas anteriores, guarda tu trabajo y vuelve a abrir el editor. |
| Codex | Comprueba el inventario en una conversación nueva. Si sigue desactualizado, guarda el trabajo y vuelve a abrir la aplicación que aloja Codex. |

Las etiquetas pueden cambiar según el cliente. Consulta las referencias de
[Claude Code](https://code.claude.com/docs/en/mcp#stdio-servers-that-exit-or-fail-to-start),
[Antigravity](https://antigravity.google/docs/mcp/) y
[Codex](https://developers.openai.com/codex/app-server/).

## Resolver problemas

| Síntoma | Primera comprobación |
| --- | --- |
| La terminal no encuentra `odoo-dev` | Desde Odoo Dev prueba `.venv/bin/odoo-dev doctor --json`. Si funciona, revisa el PATH o activa el entorno. |
| Veo menos herramientas y el motor informa 32 | Comprueba la ruta del servidor en el cliente, reconecta y abre una conversación nueva. Repite la consulta de UX. |
| El cliente muestra 32, pero desconoce `view_type` | Verifica la firma de `get_development_blueprint`. Puede haber otra copia de la misma edición o una sesión con parámetros antiguos. |
| Falta la fuente local | Revisa `odoo-dev sources -v 19`. Indica la raíz de Odoo que contiene `odoo/release.py`. |
| No aparece un método | Revisa el proveedor con `--addon`, sus dependencias, el checkout y el registro instalado. Evita crear una API a partir de una suposición. |
| El análisis de impacto sale vacío | Comprueba la raíz común de los addons, el commit de partida y los archivos incluidos en Git. |
| Se bloquea la entrega | Consulta `errors`, `required_evidence` y el procedimiento de CI. Corrige la causa y repite las pruebas del candidato. |

Para incorporar una solución al catálogo, documenta el fallo, la versión, la
corrección y la prueba que evita repetirlo. Sigue la
[guía de mantenimiento](maintenance.md). Para más opciones consulta
[la referencia de las 32 herramientas](../README.md#available-mcp-tools).
