# Revisión de la consola y el laboratorio de Odoo Dev

Se revisó el paquete como aplicación Python. Las pruebas de interfaz invocaron el programa en una carpeta temporal y utilizaron datos ficticios. El análisis de arquitectura leyó las importaciones de Python. Ningún control necesitó una base empresarial.

## Qué se corrigió

| Observación reproducida | Cambio | Prueba que lo protege |
| --- | --- | --- |
| Sin argumentos, la CLI terminaba con código 2. La lista inicial de comandos ocupaba una línea de 267 caracteres. | La bienvenida devuelve 0. La ayuda agrupa 36 comandos en cinco áreas y ajusta sus columnas. | `test_console.py` comprueba la bienvenida y ayudas de 48 y 64 columnas. |
| La ayuda de acciones anidadas carecía de ejemplos y varios argumentos no tenían explicación. | Cada página muestra uso, ejemplo y opciones. El menú permite explorar sin ejecutar una operación. | Se analiza la sintaxis de los ejemplos de 36 comandos y 13 acciones sin invocarlos. |
| Los errores de argumentos podían ignorar `--json` y repetir la entrada. El orden de `--json` cambiaba la salida de `learn status`. | Los errores de uso devuelven código 2, una guía de recuperación y, cuando se solicita, JSON. Se conservan las opciones del comando padre. | Pruebas con argumentos ficticios, valor numérico inválido y dos órdenes de opciones. |
| El analizador de argumentos admitía prefijos como `--ru`. | Las opciones largas exigen el nombre completo. | Rechazo de dos prefijos en comandos con efectos. |
| Un registro con `FAIL:` y un resumen de cero fallos podía producir un resultado positivo. Se aceptaba también un segundo encabezado con otra serie. | Un fallo explícito o series incompatibles invalidan la ejecución aunque el proceso termine con código cero. | `test_toolkit.py` incluye cinco contradicciones y un control con dos encabezados de la misma serie. |
| El inventario dependía de la validación que lo consumía. El asistente de proyectos y el de instalación se importaban mutuamente. | Se aislaron la lectura en `inventory.py` y las preguntas comunes en `console.py`. Se mantienen las importaciones anteriores desde `project.py`. | `test_import_graph.py` comprueba el orden de importación sin ejecutar los módulos analizados. |

## Edición 1.2.0 — perfil de proyecto, actualización de guías y binario nativo

- **Perfil portátil por proyecto:** `odoo-dev init` guarda `.odoo-dev-project.json` con serie y flujo sin rutas ni secretos; `apply_profile` hereda preferencias dentro del repositorio, respeta `-v` explícito y `--no-project`, y nunca afecta a `gate`.
- **Instalación y sincronización de guías:** `odoo-dev install --detected` y `odoo-dev update [--apply]` detectan clientes locales, previsualizan cambios y preservan archivos editados por el usuario.
- **Empaquetado nativo y portabilidad:** `scripts/build_native.py` (`make native`) verifica y empaqueta los siete recursos leídos vía `__file__` (`skills/`, `manual-de-uso.md`, `widget_catalog.json`, `odoo-dev/SKILL.md`, `checksums.py`, `guard_files/`, `graphify_worker.py`), incluye los submódulos de carga diferida de `odoo_dev` y excluye los adaptadores opcionales (`mcp`, `docker`). `.gitattributes` fija finales LF para mantener estables las huellas SHA-256 en Windows.
- **Correcciones adicionales:** se añadieron alias en `guidance.compatibility` (`res.groups`, `category_id`, `oe_chatter`, `card`, `_compute_display_name`, `models.Constraint`, `odoo.osv.expression`), ejemplos faltantes en `cli_help.EXAMPLES` y aislamiento de `HOME`/`ODOO_DEV_SOURCES` en `tests/test_mcp.py`. Cubierto por `tests/test_release_120.py`.

## Pruebas de la CLI 1.1.0

La adaptación del [artículo de AWS Builder Center](https://builder.aws.com/content/3LIlfcvTWM8oGzOE2N24cSXIzVA/convierte-tus-scripts-y-cli-en-herramientas-ai-native-con-skills-en-kiro)
separa las decisiones de la IA de la ejecución en Python. El menú utiliza Rich
y navegación con flechas en terminales POSIX compatibles. Los argumentos siguen
en el mismo parser que produce la ayuda. El motor y el servidor MCP mantienen sus contratos.

Se midió la salida de cinco consultas ficticias usando `o200k_base` con
`tiktoken 0.14.0`. La ruta temporal se sustituyó por `/demo`. No se incluyen
la entrada del usuario ni las instrucciones del modelo.

| Consulta | JSON original | JSON compacto | TOON del resumen |
| --- | ---: | ---: | ---: |
| Plan de un reporte con un millón de filas | 409 | 262 | 274 |
| Cambio de campo que afecta un reporte | 1920 | 455 | 447 |
| Diagnóstico de permisos | 213 | 140 | 148 |
| Inventario de dos módulos | 130 | 96 | 115 |
| Grafo pequeño | 54 | 55 | 65 |

El ahorro principal proviene de seleccionar el contenido. El JSON original
puede ser mejor en consultas cortas. TOON conservó los datos del resumen en
las cinco pruebas. El resumen de análisis incluyó el consumidor, archivo,
línea, prioridad, controles pendientes y el estado de entrega bloqueada.
Para revisar la evidencia completa sigue siendo necesario `--json`.

Reproduce la medición en un entorno temporal con el proyecto instalado.
La primera ejecución puede descargar el vocabulario público del tokenizador.

```bash
uv run --with tiktoken==0.14.0 python tests/agent_benchmark.py
python -m unittest discover -s tests -p test_agent_cli.py
```

[Las 16 peticiones de evaluación](../tests/skill_activation.json) incluyen diez
casos Odoo y seis controles negativos. En cada cliente abre una sesión sin
contexto previo y presenta solo el campo `query` de cada caso en un entorno
ficticio de solo lectura. Anota si se cargó la skill o se invocó la herramienta.
Calcula por separado los aciertos sobre diez positivos y las activaciones
erróneas sobre seis negativos. Registra cliente, modelo y versión. Estos casos
permiten evaluar la activación por cliente. Las pruebas automáticas de la CLI
solo verifican las respuestas después de elegir la herramienta.

## Qué se verificó en la edición 1.0.0

- **Arquitectura.** El análisis local con [Graphify](https://github.com/Graphify-Labs/graphify) y componentes fuertemente conexas encontró dos grupos con ciclos tras introducir la nueva consola. El grafo posterior de 51 archivos Python del primer nivel de `src/odoo_dev` y 157 relaciones relativas quedó sin ciclos. El conteo incluye importaciones dentro de funciones. Los ciclos previos eran acoplamiento estructural, sin afirmar que causaran un fallo de arranque.
- **Pruebas.** En Python 3.10 con los adaptadores pasaron 166 pruebas. Las cuatro de ClickHouse se ejecutaron por separado con el motor embebido y también pasaron. En Python 3.12 con la distribución mínima pasaron 164 y se omitieron cinco por dependencias opcionales. Ambas ejecuciones comparten pruebas.
- **Empaquetado.** Se validaron el archivo de fuentes y el wheel con Twine. El manual se leyó desde el wheel instalado en un entorno aislado y fuera del repositorio. La ayuda y el menú se probaron también en una terminal interactiva.
- **Tiempo de respuesta.** En el equipo de prueba, la bienvenida tardó 59 ms, la ayuda general 69 ms y el capítulo de vistas 67 ms. Son medianas de siete procesos por consulta tras descartar el primer proceso, con Python 3.12, salida capturada y 80 columnas. El resultado depende del equipo.
- **Alcance.** Bandit revisó el código Python y Trivy buscó secretos en el material distribuible. Estos resultados no acreditan la seguridad de un despliegue ni la compatibilidad funcional de addons en una instancia concreta. No se ejecutaron instalaciones de Odoo con estas pruebas de consola.

## Criterios y repetición

La revisión usa las cinco dimensiones de [Addy Osmani](https://github.com/addyosmani/agent-skills/tree/main/skills/code-review-and-quality), las pruebas de experiencia del desarrollador de [gstack](https://github.com/garrytan/gstack/tree/f734b468a282d88cbfe40612012b2e78b6dfe342/devex-review), el ciclo de pruebas de [Matt Pocock](https://github.com/mattpocock/skills/tree/61703f8f71d668e40369940cc95e0d758d02e67b/skills/engineering/tdd) y la separación de responsabilidades de [pstack](https://github.com/cursor/plugins/tree/21fd23b108e61ccfbc99f48a07a3168dbec8e052/pstack/skills/principle-boundary-discipline).

Desde la raíz del proyecto y con el entorno de desarrollo activo, ejecuta las pruebas de Python. Los comandos de ayuda pueden consultarse desde cualquier carpeta.

```bash
python -m unittest discover -s tests -p test_console.py
python -m unittest discover -s tests -p test_import_graph.py
python -m unittest discover -s tests -p test_toolkit.py -k lab
python -m unittest discover -s tests
odoo-dev menu
odoo-dev help workspace init
odoo-dev docs vistas
```

El [manual de uso](manual-de-uso.md#primera-consulta) explica los modos de salida, las opciones de navegación y los códigos de retorno.
