# Fallos de volumen y conciliación en Odoo

Casos de Odoo 18. Las cifras siguientes corresponden a un laboratorio sintético.
Contrasta el código, rol y distribución de datos de cada instalación.

## Intervalos dispersos · sparse-sequences

Un cron de contabilización agotó memoria al buscar predecesores de secuencias.
En la copia 18, `account.move._compute_made_sequence_gap` agrupa por diario y
prefijo y busca entre el mínimo y el máximo desplazados una unidad. Un lote de
dos números muy distantes puede cargar años de registros. Se confirmó en la
fuente local el campo almacenado y el dominio. En la copia 17 no se localizaron
esos dos símbolos en el alcance revisado. En la 19 consultada el método está vacío
y el campo se gestiona en otro recorrido. Verifica también las extensiones.

1. Compara dos lotes iguales, uno contiguo y otro disperso, con huecos auténticos,
   varios diarios, prefijos, estados y documentos sin numerar. Cuenta filas
   solicitadas, filas materializadas, consultas y pico de memoria.
2. Si el contrato requiere solo predecesores, contrasta con el conjunto exacto de
   claves por grupo en lotes acotados. Si debe recorrer un intervalo, conservar
   esa semántica y probar particiones por amplitud. Limitar arbitrariamente el
   resultado puede inventar huecos.
3. Comprueba que los resultados coinciden al publicar, cancelar y reintentar.
   Evita generalizar un parche que omita el cálculo o fuerce indicadores por SQL.
   Un valor incorrecto puede ocultar un hueco contable.
4. El detector `orm.sparse_range` identifica dominios literales con límites
   min/max del mismo conjunto en un campo y sin límite positivo literal.
   Es una señal de riesgo. Los dominios dinámicos y los disparadores nativos
   indirectos requieren inspección adicional.

En el ensayo equivalente sobre un modelo artificial, buscar dos claves entre
40.000 registros cargó 32.000 filas visibles frente a 2 por pertenencia.
No se provocó un agotamiento real de memoria ni se contabilizaron facturas.

## Un indicador desconocido cambia un consolidado · tax-null

Una clasificación de tercero opcional podía dejar importes gravados fuera de
dos ramas de un consolidado. En SQL un indicador desconocido no cumple ni
la condición ni su negación. El total de un documento gravado podía terminar
en la columna de exentos aunque el importe del impuesto siguiera existiendo.

Fija una sola operación y repítela con indicador verdadero, falso y nulo.
Contrasta base, importe de impuesto, exento y retención contra sus líneas de
origen, por compañía, moneda, categoría y corte. Incluye reversos y redondeo.
No transformes automáticamente un dato desconocido en una clasificación fiscal.
La regla de negocio debe estar acordada para la localización instalada.

## Reintentos pospuestos · retry-index

Una cola devolvía pocos trabajos pero examinaba los pendientes futuros.
Prueba vencidos, fecha nula, fecha futura y cambio de día. Compara primero los
identificadores elegibles y su orden. Revisa luego el plan sobre una copia.
Si se usa un índice de expresión parcial, contrasta expresión, predicado,
columnas iniciales, estadísticas y selectividad con la consulta real.

En una tabla artificial, dos predicados equivalentes con el mismo índice de
expresión seleccionaron 1.083 filas de 40.000. Uno descartó 38.917 al filtrar.
El segundo usó el índice. La elección del plan depende de la distribución.
Verifica además exclusión entre workers, reanudación e idempotencia.
