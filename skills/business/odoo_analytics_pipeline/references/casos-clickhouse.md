# Reportes de Odoo sobre ClickHouse

Casos de integración observados en Odoo 18. Confirma la versión del servidor
analítico, el esquema, el motor y el traductor instalados. No apliques estas
transformaciones automáticamente a consultas del ORM.

## Paginación del libro mayor · ch-pagination

En una consulta compuesta, el sufijo generado para PostgreSQL producía el
código 62. En el motor embebido probado, la combinación de ramas entre
paréntesis y `OFFSET n LIMIT m` también falló.

- Prueba una selección exterior sobre la unión, con orden global determinista,
  desempate único, `LIMIT m OFFSET n` y alias de salida explícitos. Comprueba
  nombres y tipos consumidos por el reporte, incluida la precisión decimal.
- Conserva parámetros, orden interno necesario y límites de las subconsultas.
  Evita reescrituras globales por texto. Prueba literales que contengan esas
  palabras, CTE, alias implícitos y explícitos, uniones y traducción repetida.
- Compara primera, intermedia, última y siguiente página vacía con el resultado
  completo al mismo corte. Una pantalla paginada no demuestra que un PDF o
  Excel que pide todo sea seguro. Para exportaciones muy grandes, evaluar un
  recorrido por clave estable con un corte fijo.

## Las bajas vuelven a sumar · ch-tombstones

Con un motor de reemplazo versionado y una marca de baja ordinaria,
`FINAL` puede conservar como ganadora la fila borrada. Verifica la clave de
ordenación, identificador de origen, empresa, columna de versión y significado
de borrado antes de elegir una estrategia. En el ensayo se usó una marca que
el motor no interpreta por sí mismo.

Prueba alta, corrección, repetición, versión atrasada y baja. Resuelve la
última versión antes de excluir bajas. Comprueba también la tabla derecha de
cada unión y claves iguales en dos compañías. Filtrar versiones antiguas en
un orden equivocado puede resucitar una fila. En el ensayo quedaron 140
unidades con la baja incluida, 40 al respetarla y 800 en otra compañía.

## Desconexión o límite de recursos · ch-fallback

Clasifica conexión rechazada, DNS, TLS, errores de sintaxis, tiempos agotados y
límites de memoria por separado. Prueba cada excepción con un doble del cliente.
Un error de recursos al desplegar todos los apuntes no debe trasladar la misma
consulta ilimitada a PostgreSQL. Tampoco se debe interpretar una caída como
un saldo cero. Ante un fallo de TLS, conserva la validación del certificado.

Solo ofrecer una segunda fuente con autorización equivalente, corte compatible,
presupuesto comprobado y política explícita. Limitar intentos, impedir recursión
y comprobar que el registro de diagnóstico dice qué fuente respondió realmente,
incluso si se conserva el último dato. Esta rama se revisó en el historial y las
pruebas del proyecto. No se simuló un corte en ninguna red real.

## Corte y exportación · ch-cut

Una copia histórica de PostgreSQL y una réplica activa pueden diferir aunque
ambas consultas sean correctas. Registra la fecha de la copia y la última
operación replicada. Alinea el intervalo fiscal, los saldos de apertura y la
precisión. Si hubo correcciones retroactivas, filtrar por fecha contable puede
ser insuficiente. Repite con dos fuentes al mismo estado antes de cambiar SQL.

Comparar conteos, saldos, moneda, compañía, anulaciones y permisos bajo la misma
marca de sincronización. Probar el caso de dos pagos de una factura para detectar
duplicaciones por uniones. Comprobar ACL, reglas y alcance real del usuario,
incluida la exportación. Mostrar la frescura y el origen. Ante un límite excedido,
avisar o generar el resultado completo por lotes. Evitar entregar un total parcial
como definitivo. Medir el pico al ensamblar el resultado además del pico por lote.
