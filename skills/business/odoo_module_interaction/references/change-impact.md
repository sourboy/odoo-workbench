# Verificación de cambios entre módulos y reportes

El módulo que guarda un dato puede seguir funcionando cuando una vista,
un informe o una exportación todavía espera el formato anterior. Conservar
una prueba en el consumidor que compruebe el resultado de negocio.

## Antes de modificar o fusionar una rama

1. Identificar la revisión sana, la serie real y los addons del entorno.
   Incluir en el alcance el módulo de origen, los puentes y los reportes.
   Si están en repos separados, preparar dos árboles equivalentes con
   todos los repos en sus revisiones respectivas.
2. Desde la raíz común de addons, ejecutar `odoo-dev impact . -v 19 --strict`.
   Sustituir 19 por la serie objetivo. Por defecto se compara el árbol de
   trabajo con HEAD. En un PR usar `--base SHA` con el ancestro común o el
   SHA de destino cuando se prueba el resultado de la fusión. En dos carpetas
   usar `--before ../anterior`. Con MCP llamar a `get_change_impact` con
   project_path actual, previous_path anterior y odoo_version.
3. Leer `changes` y seguir `impact_chains`. La dirección va del proveedor al
   consumidor, incluso a través de módulos intermedios. Revisar `contracts`
   y las coincidencias por archivo y línea en `references`. Comprobar el
   modelo real de cada coincidencia, sus dependencias y el orden de carga.
   Otra clase puede declarar un campo homónimo.
4. Verificar cada entrada de `test_addons` con sus dependencias. Con código
   de confianza y Docker local autorizado añadir `--run` al mismo comando.
   Revisar cada etapa y el nombre de las pruebas fallidas. Confirmar que los
   casos existentes ejercitan el cambio. Si solo validan permisos, escribir
   además una prueba que invoque el reporte y compare su contenido.
5. Para actualizaciones reales instalar la revisión anterior en una base
   aislada con datos sintéticos, cambiar a la candidata y ejecutar la
   migración del proyecto. El laboratorio comprueba instalación y actualización
   del mismo código candidato. Un cambio de columna también puede requerir
   preservar datos históricos y adaptar índices y consumidores externos.

## Cómo escoger las pruebas

| Cambio | Consumidores que revisar | Evidencia mínima |
| --- | --- | --- |
| Campo renombrado, almacenamiento o tipo | Vistas, QWeb, dominios, relacionados, SQL, XLSX | Abrir vista, renderizar y leer valores existentes y nuevos |
| Firma, retorno o cálculo | Herencias, llamadas RPC, cron, colas y reportes | Ejecutar con uno y varios registros, incluyendo valores nulos y reintento |
| XML ID o estructura de plantilla | ref, t-call, inherit_id, XPath y menús | Resolver la vista final y disparar la acción con el usuario habitual |
| ACL, grupos y reglas | Portal, usuarios internos, exportación, adjuntos | Permitido y denegado, cambio de compañía y caché del documento |
| Dominio, moneda o granularidad | Pivot, SQL, ClickHouse, cierre contable | Conciliar importe y recuento por compañía, período y moneda |
| Manifiesto, instalación o eliminación | Puentes, auto_install, dependencias indirectas | Instalar limpio, actualizar desde la revisión anterior y verificar datos |

En Big Data usar el mismo corte de datos y de replicación. Cubrir reversos,
duplicados y actualizaciones tardías. Medir filas leídas, consultas, tiempo y
memoria con datos representativos. Comparar contra los presupuestos del equipo.
El análisis local no consulta PostgreSQL, ClickHouse, Studio ni servicios de BI.
Añadir los consumidores externos a la matriz de pruebas del equipo.

## Regresión reproducible en Odoo 19

En el ejemplo del proyecto, `route_base` renombra `res.partner.x_route_code`
a `x_delivery_code`. Su prueba de creación pasa. La plantilla en
`route_report/report.xml` conserva el nombre antiguo en la línea 4.
La prueba `TestRouteSheet.test_render_route` solicita HTML por la acción
del reporte y busca el valor esperado. Falla al renderizar. Corregir la
plantilla y repetir ambos módulos. Para PDF comprobar además el documento
final con sus fuentes y saltos de página. Para XLSX abrir el libro y verificar
tipos, columnas y totales. No extrapolar la firma privada del render de 19
a otra serie.

## Evidencia para el equipo

Anotar base y candidato, versión, rutas incluidas, módulos afectados, pruebas
por etapa, totales esperados y obtenidos, límites y pendientes. Una referencia
literal es una hipótesis. Cero pruebas o una etapa omitida dejan trabajo pendiente.
El despliegue conserva su [auditoría independiente](../../../core/odoo_linting_cicd/references/security-gates.md).

## Fuentes de Odoo 19

- [Dependencias del manifiesto](https://www.odoo.com/documentation/19.0/developer/reference/backend/module.html).
- [Descubrimiento de pruebas, etiquetas y fases](https://www.odoo.com/documentation/19.0/developer/reference/addons/testing.html).
- [Herencia y resolución de vistas](https://www.odoo.com/documentation/19.0/developer/reference/user_interface/view_records.html).
- [Directivas QWeb](https://www.odoo.com/documentation/19.0/developer/reference/frontend/qweb.html) y
  [acción de reporte de la rama 19](https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_actions_report.py).
