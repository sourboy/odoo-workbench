# Elegir la vista y el widget de Odoo

Empieza por una acción del usuario. Si cobra facturas, necesita reconocer qué
venció, cuánto queda por cobrar y qué puede hacer. Si concilia apuntes, necesita
comparar debe y haber sin confundir monedas. Son dos pantallas distintas.

Ejecuta `odoo-dev ux "cobranza de facturas" -v 19 --local`. Sustituye la serie y
la tarea. Consulta con `--json` el modelo, identificador XML, archivo y registro
de cada widget. El identificador es una referencia para estudiar. Para heredar
una vista, confirma que el modelo, el módulo instalado, los permisos y el XML
resuelto sean los correctos. Una extensión puede alterar la vista final.

## Elige el recorrido y la jerarquía visual

| Trabajo | Entrada y composición | Evita |
| --- | --- | --- |
| Facturación y cobranza | Lista con documento y cliente, vencimiento, saldo con moneda y estado de pago. En el detalle distingue situación de cobro de estado contable. | Sumar importes en distintas monedas o presentar un botón de cobro sin comprobar el saldo y los permisos. |
| Apuntes contables | Periodo, compañía, diario y cuenta. Fecha y asiento como ancla, debe y haber juntos, importe en divisa separado. Abre el asiento desde el detalle. | Traer todo el histórico o calcular saldos acumulados registro por registro al abrir. |
| Ventas | Cotizaciones pendientes en lista. En el formulario, cliente y vigencia antes de las líneas, total al pie y acción principal según estado. | Mezclar entrega, factura y aprobación en un estado ambiguo. |
| CRM | Kanban por etapa. Oportunidad, cliente e importe, próxima actividad y responsable. Conserva una lista para revisar lotes. | Arrastre libre si hay validaciones o permisos de transición. |
| Proyecto | Tarea, responsable y plazo en la tarjeta. Usa calendario para compromisos reales. Subtareas y horas en detalle. | Progreso ficticio o cargar cada relación en cada tarjeta. |
| Inventario | Lista de excepciones. En el detalle sigue el recorrido de origen a destino, cantidad, unidad y lote. Ensaya teclado y lector. | Poner una operación irreversible en un interruptor. |
| Contactos | Identidad y contacto en el primer bloque. Foto pequeña cuando ayude. Direcciones y administración en pestañas. | Exigir abrir el formulario para llamar o enviar un correo. |
| Informe | Pivot o gráfico con periodo, medida, unidad y dimensión. Pasa al detalle con el mismo dominio y los mismos permisos. | Forzar un widget de formulario en una medida o cargar millones de filas en el cliente. |
| Asistente | Abre desde la acción relacionada. Muestra selección, opciones, alcance y coste. Usa pie con acción y Cancelar. | Perder filtros al volver o mostrar éxito antes de finalizar un trabajo largo. |

Para una extensión, busca primero una acción existente, una entrada hermana o
un botón estadístico. Reserva **Informes** para análisis y **Configuración**
para responsables autorizados. Separa filtros de trabajo removibles de dominios
permanentes. Aplica ACL, reglas de registro y comprobaciones en el servidor.

## Matriz de cambios revisados

La tabla resume diferencias de la selección revisada. Consulta el registro del
cliente instalado para evaluar otras versiones, parches o widgets de terceros.

| Serie | Lista y tarjeta | Modificadores y cliente | Diferencias relevantes |
| --- | --- | --- | --- |
| 15 | `tree`, `kanban-box` | `attrs` / `states`, cliente legado y Owl 1 | `selection_badge` para selection. Para pocas alternativas many2one evalúa `radio`. `percentage` en float. |
| 16 | `tree`, `kanban-box` | `attrs` / `states`, Owl 2 | `selection_badge` declara selection y many2one. `percentage` también admite integer. |
| 17 | `tree`, `kanban-box` | Expresiones directas, Owl 2 | `image` sobre binary. Para ocultar una columna entera revisa `column_invisible`. |
| 18 | `list`, `card` | Expresiones directas, Owl 2 | `image` también declara many2one. Confirma modelo, campo de imagen y acceso. |
| 19 | `list`, `card` | Expresiones directas, Owl 2 | `monetary` acepta también integer y `many2many_tags` declara one2many. Comprueba escritura y cardinalidad antes de elegir. |
| 20 | `list`, `card` | Expresiones directas, Owl 3 en la revisión consultada | Para vencimiento comprueba `relative_date`. Para elegir, distingue `badges_selection` de `badges_many2one`. Revalida opciones, assets y comportamiento al migrar. |

## Fragmentos de campo

Inserta solo el ejemplo que corresponda en una vista compatible. El modelo de
ejemplo debe tener una fecha `date_deadline` y una selección `stage_code`
con pocas alternativas. Conserva una fecha exacta en el detalle, comprueba el
huso horario y prueba fechas vacías, vencidas, de hoy y futuras.

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Vista que muestre date_deadline de tipo date o datetime. Verifica el cliente instalado."} -->
```xml
<field name="date_deadline" widget="remaining_days"/>
```

<!-- odoo-example: {"versions": [20], "level": "source-reviewed", "requires": "Campo date o datetime. Verifica el formato relativo en el cliente objetivo."} -->
```xml
<field name="date_deadline" widget="relative_date"/>
```

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Formulario con stage_code selection editable y pocas alternativas autorizadas."} -->
```xml
<field name="stage_code" widget="selection_badge"/>
```

<!-- odoo-example: {"versions": [20], "level": "source-reviewed", "requires": "Formulario con stage_code selection editable y pocas alternativas autorizadas."} -->
```xml
<field name="stage_code" widget="badges_selection"/>
```

<!-- odoo-example: {"versions": [20], "level": "source-reviewed", "requires": "Formulario con category_id many2one y conjunto pequeño de opciones visibles para el usuario."} -->
```xml
<field name="category_id" widget="badges_many2one"/>
```

Un widget que declara un tipo compatible puede necesitar opciones, campos
adicionales o un contexto específico. Comprueba moneda y redondeo en
`monetary`, secuencia y orden en `handle`, máximo en `progressbar` y coste y
permisos del contador en `statinfo`. Para una lista densa, conserva un texto
corto en la insignia y utiliza el color solo como refuerzo.

## Verificar antes de entregar

1. Inspecciona la vista efectiva en modo desarrollador, las heredadas y la acción
   usada por el rol. Compara la rama instalada con `odoo-dev ux "ventas" -v 18 --view form --local`.
   Para otra copia usa `--source RUTA`. Se comparan huellas de los archivos de
   referencia, sin importar el addon ni ejecutar JavaScript. Una diferencia
   requiere revisión. Una coincidencia tampoco confirma el paquete de assets activo.
2. Contrasta un caso específico con `odoo-dev ux -v 19 --view list --widget monetary --field-type integer`.
   `type_mismatch` indica conflicto con los tipos revisados. `not_in_catalog`
   indica que falta evidencia. Identifica el proveedor y su dependencia antes
   de proponer reemplazos. Revisa las advertencias de `odoo-dev review RUTA -v 19`.
3. Prueba con una cuenta operativa desde el menú. Crea, guarda, reabre, edita,
   busca, agrupa y vuelve al origen. Prueba lista vacía, error con recuperación,
   teclado y pantalla estrecha. Si una referencia obligatoria de solo lectura se
   genera en `create()`, comprueba que la vista permita enviar el formulario
   vacío de referencia y que el servidor valide la secuencia. La prueba ORM
   por sí sola puede omitir un bloqueo del cliente.
4. En millones de filas mide consultas, memoria y latencia de apertura, filtros,
   agrupaciones y detalle. Si hay una fuente analítica, muestra la fecha de
   actualización y concilia por compañía, estado, periodo y moneda. Comprueba
   que el detalle respete las mismas autorizaciones del agregado.
5. Si hace falta Owl, verifica el registro y el ciclo de vida de esa serie.
   Usa una clave propia y assets del addon. Evita reemplazar componentes globales
   para ajustar un formulario. Adjunta a CI la prueba del flujo y sus límites.

Consulta las [arquitecturas de vista](https://www.odoo.com/documentation/19.0/developer/reference/user_interface/view_architectures.html),
el [registro legado de 15](https://github.com/odoo/odoo/blob/3a28e5b0adbb36bdb1155a6854cdfbe4e7f9b187/addons/web/static/src/legacy/js/fields/field_registry.js)
y el [registro de campos de 20](https://github.com/odoo/odoo/tree/7ca79ae4c688ebdcba2134fb33988212e46dbd2d/addons/web/static/src/views/fields).
El comando entrega la ruta y la huella de cada archivo examinado. No asumas
que un identificador XML terminado en `tree` implica una raíz `tree`.
