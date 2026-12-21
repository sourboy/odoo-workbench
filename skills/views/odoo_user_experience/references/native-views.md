# Vistas nativas que vale la pena usar como referencia

Estas son referencias por tarea. La vista adecuada depende del rol, el volumen
y el tipo de decisión que se toma en la pantalla.

| Tarea | Vista de entrada | Referencia nativa para estudiar |
| --- | --- | --- |
| Registrar y aprobar documentos | Lista con filtros de trabajo y formulario con estado, acción y detalle | Ventas 18, cotizaciones y pedidos. Observar statusbar, botones estadísticos y filtro de mis cotizaciones. |
| Priorizar y mover etapas | Kanban agrupado cuando existe un flujo real | CRM 18, oportunidades. Observar grupos, tarjeta con pocos datos y creación rápida vinculada a una vista. |
| Revisar muchas líneas y resolver excepciones | Lista con estado legible, filtros selectivos y columnas opcionales | Inventario 18, movimientos detallados. Observar estado con badge y formulario con estado separado. |
| Comparar períodos, cuentas o compañías | Pivot o gráfico para agregados, lista acotada para detalle | Estudiar las vistas por serie. Definir grano y moneda, y verificar autorización independiente del agregado y del detalle. |

- [Odoo 18, Ventas](https://github.com/odoo/odoo/blob/18.0/addons/sale/views/sale_order_views.xml)
- [Odoo 18, CRM](https://github.com/odoo/odoo/blob/18.0/addons/crm/views/crm_lead_views.xml)
- [Odoo 18, movimientos detallados de Inventario](https://github.com/odoo/odoo/blob/18.0/addons/stock/views/stock_move_line_views.xml)
- [Odoo 18, arquitectura de vistas](https://www.odoo.com/documentation/18.0/developer/reference/user_interface/view_architectures.html)

## Menús, filtros y acciones

Nombrar documentos y trabajos en el idioma del usuario. Para una extensión,
preferir un menú hermano relevante o un botón estadístico si el acceso se
entiende desde el registro. Evitar menús duplicados que abran el mismo flujo.
Usar submenús para distinguir operaciones, informes y configuración cuando
cada grupo tenga contenido suficiente.

Usar filtros por trabajo pendiente, estado, fecha, responsable y compañía cuando
sean útiles. Un `search_default_<nombre>` apunta al nombre de filtro o campo de
la vista de búsqueda. Un filtro default debe ser visible y removible. Si una
restricción es permanente por contrato de la acción, diseñar el dominio de
acción. La seguridad se aplica además en servidor.

Con millones de filas, probar el primer acceso, búsqueda y agrupación con
usuarios representativos. Mostrar filtros iniciales útiles y limitar el detalle
por fecha o dominio. Revisar el coste de totales, contadores y agrupaciones.
Para una exportación lenta, mostrar una solicitud y su estado desde el ERP.

## Widgets por significado

| Widget o patrón | Úsalo cuando | Comprueba |
| --- | --- | --- |
| `badge` | Hace falta escanear un estado corto en lista | Texto entendible sin color y decoraciones coherentes con el estado. |
| `statusbar` | Un documento tiene un flujo con etapas relevantes | Transiciones a través de acciones nativas autorizadas. Un campo clickable puede saltarse reglas funcionales si el modelo no protege la transición. |
| `many2many_tags` | Un registro tiene pocas etiquetas significativas | Límites visuales, búsqueda y coste del selector. Para cientos de relaciones usar lista o detalle. |
| `monetary` | El importe se interpreta junto con su moneda | Moneda disponible en la vista y política de redondeo y totales. |
| `oe_stat_button` | El detalle relacionado se entiende desde un registro | Cuenta y resultado según permisos y compañía. Evitar cálculos costosos en cada apertura. |

Verificar el registro del widget, su tipo de campo y sus opciones en la rama
instalada. Los nombres o componentes de una rama más reciente pueden variar.
Aplicar `tree` y `kanban-box` en 15–17 y `list` y `card` desde 18 según la
arquitectura pertinente. Los modificadores usan `attrs` en 15–16 y expresiones
directas desde 17. Confirmar si el widget depende de un addon instalado.

## Complementos de comunidad

En 18.0, [OCA web_responsive](https://github.com/OCA/web/tree/18.0/web_responsive)
es una opción para evaluar ajustes de navegación y diseño del cliente. Se revisa
por instalación, porque afecta al cliente web más allá de un módulo.
[OCA web_m2x_options](https://github.com/OCA/web/tree/18.0/web_m2x_options)
es un candidato para ajustar opciones relacionales cuando las opciones nativas
no bastan. Comparar con Enterprise y con otros addons de interfaz. Confirmar
manifiesto, licencia y pruebas en la versión de destino. Estas opciones de UI
no cambian los permisos para crear o escribir registros.

## UX en Odoo 20.0

Las vistas de Ventas y CRM de la rama conservan `list`, `card` y
`chatter`. Antes de portar JavaScript desde 18–19, revisar el cambio a Owl 3
y las APIs de los servicios en la rama real. Para addons web, consultar
el catálogo por versión y probar el cliente con la combinación instalada.
