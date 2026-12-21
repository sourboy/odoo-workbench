# Verificación de cambios de Odoo

Ejecuta el análisis en el proyecto de addons. La carpeta debe incluir también
los consumidores. Si seleccionas un único módulo, solo podrás ver cambios
dentro de ese módulo.

## Desarrollo diario

```bash
# Cambios locales respecto a HEAD, incluidos archivos nuevos y eliminados
odoo-dev impact . -v 19

# Rama con commits. Sustituir origin/19.0 por la referencia de tu equipo
BASE=$(git merge-base origin/19.0 HEAD) && odoo-dev impact . -v 19 --base "$BASE" --strict --json

# Dos carpetas separadas de la misma serie, incluso sin Git
odoo-dev impact ./actual -v 19 --before ./anterior --strict

# Con código de confianza, imágenes locales y autorización para Docker
odoo-dev impact ./actual -v 19 --before ./anterior --run --strict
```

La comparación predeterminada toma el contenido en disco, incluso cambios
sin preparar, archivos ignorados dentro del alcance y fuentes nuevas. No es
una comparación exclusiva del índice de Git. Usa una copia limpia del candidato
en CI. La base debe estar presente localmente. El comando resuelve un único
commit y usa [ls-tree](https://git-scm.com/docs/git-ls-tree) y
[cat-file](https://git-scm.com/docs/git-cat-file) para leer objetos en una
carpeta temporal. No cambia de rama, descarga commits ni ejecuta código
del addon durante la inspección. Para proyectos con varios repositorios,
usar dos árboles independientes con la misma distribución de carpetas.

## Qué devuelve

- `base_commit` identifica la revisión resuelta en el modo Git.
  `changes` distingue módulos añadidos, modificados o retirados.
- `contracts` compara modelos literales, campos declarados mediante
  `fields.*`, métodos e identificadores XML. Una definición puede cambiar sin
  que cambie la firma. Un renombrado aparece como retirada del nombre anterior.
- `references` incluye el primer uso candidato por símbolo y archivo, con
  número de línea. No copia el texto del código. Revisa nombres homónimos,
  comentarios y referencias que ya se hayan adaptado a la nueva firma.
- `impact_chains` muestra un camino por módulo, desde el proveedor al
  consumidor, combinando los dos grafos de dependencias y coincidencias
  literales. Cada módulo editado inicia su propia cadena.
- `test_addons` indica a quién probar. `support_addons` incluye las dependencias
  locales necesarias para instalarlos. `dependencies_outside_scan` puede
  incluir módulos estándar de la imagen y dependencias realmente ausentes.
  Confirmar la resolución en el servidor. `report_candidates` incluye
  plantillas, acciones de reporte, archivos SQL y métodos de reporte reconocidos.
- `ok` representa solo el resultado del comando seleccionado. En modo normal
  una advertencia permite continuar. `--strict` devuelve estado 1 por
  referencias a símbolos retirados o con firma o tipo distinto, módulos
  retirados o ausencia aparente de pruebas. También fallan los errores de
  lectura, serie, dependencias retiradas aún requeridas y pruebas fallidas.
  `runtime_validation: not-run` significa que falta la ejecución en Odoo.
  Una ejecución solicitada sin módulos seleccionados falla.

## Usar con IA o Python

```python
from pathlib import Path
from odoo_dev.impact import analyze_changes

report = analyze_changes(Path("actual"), Path("anterior"), "19", strict=True)
print(report["impact_chains"])
```

La operación de lectura `get_change_impact` usa las dos carpetas.
Se puede consultar por MCP o desde la CLI. El servidor no ejecuta Git ni Docker.

```bash
odoo-dev call get_change_impact '{"project_path":"./actual","previous_path":"./anterior","odoo_version":"19","strict":true}'
odoo-dev read odoo_module_interaction -v 19 --reference change-impact.md
```

## Integración en el pipeline de un proyecto

Configura una tarea obligatoria sobre el candidato exacto. Prepara la CLI
desde una versión de confianza y la historia de Git necesaria. El ejemplo
supone que CI proporciona el SHA de comparación y la serie del proyecto.
Cambia `addons` si el repositorio tiene otra estructura.

```bash
set -eu
: "${BASE_SHA:?Falta la revisión de comparación}" "${ODOO_SERIES:?Falta la serie}"
odoo-dev impact addons -v "$ODOO_SERIES" --base "$BASE_SHA" --strict --json > impact.json
```

Conservar el JSON también al fallar. No seleccionar HEAD como base de una
rama ya confirmada. Si no hubo cambios en archivos cubiertos, revisar por
separado los cambios de configuración, datos e infraestructura. Ejecutar los
tests seleccionados en un runner aislado y aprobado para ese código, con la
misma base y candidato. Con el laboratorio local se añade `--run` al comando.
No entregar el socket Docker ni secretos de despliegue a código de PR sin
revisar. El pipeline del paquete valida esta herramienta. Cada repositorio de
addons debe configurar su propio control y mantener la auditoría de seguridad.

## Qué comprueba el laboratorio

Por cada módulo objetivo, crea una base temporal, solicita la instalación
y actualización del conjunto de afectados y selecciona las pruebas del objetivo
con `--test-tags /modulo`. Así las pruebas de otro módulo no ocultan una suite
vacía. Se detiene la segunda fase del objetivo cuando falla su instalación.
Se conservan resultados por etapa y los nombres de pruebas fallidas si el log
los contiene. Los módulos de apoyo se cargan según las dependencias. Para
verificar interacciones tras cargar todo el conjunto, incluir tests de fase
`post_install` en el addon adecuado y comprobar su ejecución.
Consultar [requisitos del laboratorio](odoo-dev.md#laboratorio-optativo).

Para reproducir el caso del reporte desde este repositorio con el entorno instalado:

```bash
.venv/bin/python tests/impact_demo.py
.venv/bin/python tests/impact_demo.py --run
```

La primera orden compara dos árboles sintéticos. La segunda espera que falle
el reporte desactualizado y que ambos módulos pasen tras la corrección. El
programa de demostración termina con éxito si reproduce esa secuencia.
El comando normal `odoo-dev impact --run` devuelve error si falla un objetivo.

## Límites del análisis

- Es una comparación de addons de una misma serie. No identifica los módulos
  realmente instalados ni certifica cambios entre versiones de Odoo.
- Se comparan extensiones py, xml, csv, sql, js, ts, scss, less, css, json, yaml
  e yml dentro de addons. Se excluyen directorios ocultos, entornos, cachés
  y datos del inventario. Emplear fuentes locales completas, sin enlaces
  simbólicos ni submódulos en la base Git. Se limitan las fuentes a 2 MB por
  archivo, 100 000 archivos y 256 MB por árbol, además de los límites de
  [inventario](odoo-dev.md#flujo-de-trabajo). El lector de Git limita la extracción a 90 s.
- Los nombres dinámicos, múltiples extensiones del mismo campo, llamadas
  indirectas, cambios de permisos y métodos comunes pueden escapar a las
  coincidencias de texto. No se resuelve todo el registro, la herencia final,
  las modificaciones de Studio ni la semántica del SQL. Las dependencias del
  manifiesto siguen seleccionando consumidores aunque cambie solo la lógica.
- El laboratorio ejecuta los tests existentes en la versión candidata.
  Faltan las pruebas de migración desde la versión anterior con datos,
  integraciones externas, seguridad y carga del proyecto real. Usar la
  [matriz de pruebas por tipo de cambio](../skills/business/odoo_module_interaction/references/change-impact.md).
