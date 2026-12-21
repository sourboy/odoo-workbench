# Flujos de desarrollo y control de entrega

## Preguntar por las preferencias

Consultar `odoo-dev workflow "tarea"` o `get_workflow`. Mostrar al usuario
las opciones aplicables, la recomendación y el motivo. Darle la posibilidad
de elegir una variante o cambiar los pasos. Respetar una decisión ya guardada.
Si no eligió, explicar qué opción se usará por defecto. Una preferencia de
trabajo nunca sirve como prueba de que se realizó un control.

| Flujo | Cuándo recomendarlo | Evidencia específica |
| --- | --- | --- |
| feature | Nuevo módulo o extensión | Reutilización, contratos, permisos y pruebas funcionales |
| fix | Fallo reproducible | Caso que falle antes y pase después |
| report | PDF, QWeb, XLSX o exportación | Salida renderizada, totales, moneda y autorización |
| bigdata | Memoria, recálculos masivos o ClickHouse | Volumen, latencia, memoria, conciliación y recuperación |
| migration | Cambio de serie | Fuentes de origen y destino, actualización ensayada y validación histórica |
| release | Preparación de una entrega | Artefacto, entorno de pruebas, recuperación y evidencia de CI |

Para trabajo mixto conservar los controles de cada área. Por ejemplo, al
migrar un reporte masivo exigir también renderizado, mediciones y conciliación.

## Fuentes y API nativa

1. Confirmar edición, serie, revisión desplegada y addons instalados.
   Consultar `odoo-dev sources` o `list_odoo_sources`. Si falta una serie,
   preguntar por su ruta o pedir al usuario que descargue el código completo
   de la rama correspondiente según la [instalación desde código de Odoo](https://www.odoo.com/documentation/19.0/administration/on_premise/source.html).
   Registrar solo con autorización. Para Community usar la raíz con
   `odoo/release.py`, ORM y addons. Incluir extensiones Enterprise u OCA
   autorizadas en el árbol del proyecto cuando sean necesarias.
2. Consultar el modelo con sus dependencias. Un ejemplo de lectura es
   `odoo-dev verify --model account.move --addon account --method action_post --field amount_total -v 19`.
   Leer la definición en archivo y línea. Con MCP usar `verify_odoo_api`.
   Revisar el cuerpo, la firma, el retorno, los permisos y los overrides.
3. Verificar el árbol completo con `odoo-dev verify ADDONS -v 19`. Si falta
   un nombre, comprobar imports, dependencia, serie, registro y edición.
   Las sugerencias aproximadas pueden referirse a otra operación. Evitar
   reemplazar métodos solo por semejanza.
4. En migraciones usar ambas fuentes y ambas revisiones de los addons.
   Por ejemplo, `odoo-dev verify NUEVO -v 19 --from-version 17 --before ANTERIOR`.
   Una diferencia puede reflejar un cambio en el consumidor o en el proveedor.
   Probar el flujo anterior y el nuevo. Confirmar por separado el tratamiento
   de datos existentes, identificadores, atributos de vistas y permisos.

## Riesgo y entrega

Ejecutar `odoo-dev risk ADDONS -v 19 --before ANTERIOR --strict` o
`get_module_risk`. Comunicar nivel, hallazgo, ubicación, alcance y mitigación.
La cantidad de registros introducida representa un dato declarado. El número
de filas que se recalculan o bloquean requiere medición.

- Para cálculos almacenados, identificar qué escritura dispara el cálculo y
  medir el número de registros invalidados. Estudiar [el coste de store](../../../business/odoo_bigdata_patterns/references/store-true-trap.md).
  Odoo advierte del coste de [recalcular millones de filas](https://www.odoo.com/documentation/19.0/developer/tutorials/server_framework_101/08_compute_onchange.html).
  Ensayar una migración reanudable con las [utilidades de la serie](https://www.odoo.com/documentation/19.0/developer/reference/upgrades/upgrade_utils.html)
  si están disponibles. No hacer commit manual en el flujo de negocio.
- Para datos o archivos, ensayar restauración conjunta, distinguir el
  almacenamiento de adjuntos configurado y verificar lecturas e integridad.
  Confirmar qué incluye cada [respaldo](https://www.odoo.com/documentation/19.0/developer/reference/cli.html).
- Para reportes, verificar [consumidores y cambios](../../../business/odoo_module_interaction/references/change-impact.md),
  totales, permisos, cortes de replicación y comportamiento en carga.

La entrega exige `odoo-dev gate` desde CI de confianza, junto con la
[auditoría del artefacto](../../odoo_linting_cicd/references/security-gates.md).
Un asistente puede informar requisitos pendientes. Nunca debe fabricar,
aprobar o firmar la evidencia del equipo.
