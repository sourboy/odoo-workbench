# Conciliación lenta e integraciones por lotes

Usa una base desechable, registros ficticios y servicios simulados. Describe
qué esperabas, qué ocurrió y qué observación descartaría la explicación.
Estos escenarios requieren reproducción en la instalación objetivo.

## Antecedentes de Odoo 18

### La pantalla sigue lenta tras añadir un índice · reconcile-latency

1. Repite la conciliación con los mismos datos, permisos, compañías y filtros.
   Mide por separado la primera carga y una repetición con caché.
2. Cronometra la interacción completa. Identifica las llamadas RPC, cuánto
   tarda cada una y qué parte corresponde al ORM, las consultas SQL, la
   transferencia y el renderizado. Evita sumar dos veces tiempos solapados.
3. Compara antes y después el plan y la frecuencia de la consulta sospechosa.
   Si la consulta mejora y la pantalla sigue igual, mantén el diagnóstico
   abierto. Aísla la siguiente operación que domina el tiempo total.

### Dos trabajadores terminan y el lote queda pendiente · batch-finish

En un laboratorio, procesa los dos últimos bloques en transacciones distintas.
Usa una barrera para que ambos comprueben el estado antes de que el otro
confirme su bloque. Compara con una ejecución secuencial. Después de ambas
confirmaciones, comprueba desde una tercera transacción el estado del lote y
cuántas veces se inició la siguiente etapa.

Ensaya una verificación posterior con una vista actualizada de los datos.
Repite la señal de finalización y simula la caída de un trabajador. Exige
un solo efecto por lote completo, ninguno por lote incompleto y recuperación
de los pendientes. Evita introducir confirmaciones manuales en el código del
módulo para forzar que el experimento pase.

### Saldos distintos en dos motores

Antes de cambiar el SQL, comprueba que las dos fuentes representan el mismo
estado. Consulta [corte y exportación](../../../business/odoo_analytics_pipeline/references/casos-clickhouse.md#corte-y-exportación--ch-cut).

## Integraciones sin serie confirmada

### HTTP 200 con rechazos · export-ack

Prepara cuatro registros ficticios. Uno queda excluido por permisos o por
el filtro de exportación. Comprueba el contenido enviado al doble del servicio.
Haz que confirme dos y rechace uno con HTTP 200. Verifica el contrato real de
la respuesta y conserva el rechazo visible. Repite con un identificador
faltante, una respuesta ilegible y un tiempo de espera tras la aceptación.

Solo los registros reconocidos por el contrato pasan a completados. Si la
respuesta es ambigua, concilia el estado remoto antes de reenviar. Comprueba
que el reintento conserve la trazabilidad y evite duplicados. Si el contrato
solo confirma el lote, evita atribuir éxitos individuales sin evidencia.

### El progreso supera el 100 % · export-progress

Fija un bloque de diez registros elegibles. Agrega tres entre dos páginas.
Decide qué corte o conjunto estable delimita el bloque. Comprueba que las
tres altas nuevas entren en el siguiente bloque, que los diez originales
aparezcan una vez y que los totales distingan pendientes, rechazos y éxitos.
Repite tras interrumpir y reanudar el envío. Limitar el indicador al 100 %
puede ocultar un denominador incorrecto.
