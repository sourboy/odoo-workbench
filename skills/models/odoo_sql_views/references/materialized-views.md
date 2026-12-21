# Materializaciones

Usar cuando consultas repetidas y costosas aceptan desfase. Definir frecuencia,
fecha de corte visible, coste/monitorización de refresh y reconciliación.

Para REFRESH CONCURRENTLY PostgreSQL exige vista previamente poblada y un índice
único apto sobre columnas que cubra todas las filas. Sigue tomando bloqueos; no
prometer ausencia total de locks. Verificar versión PostgreSQL y plan operativo.
No capturar cualquier excepción y ejecutar otro SQL en una transacción abortada:
propagar el fallo o aislar una recuperación deliberada mediante savepoint.

Identidad Odoo estable: evitar ROW_NUMBER sin identidad persistente, que puede
cambiar entre refresh y apuntar a otro grupo. Usar tabla resumen con clave de
negocio única e ID persistente si se requiere identidad estable. No usar hashes
truncados sin manejo de colisiones. Preservar compañía, moneda y dimensiones de
seguridad. No recrear con DROP CASCADE en init sin analizar dependencias/upgrade.

Los campos del SELECT deben existir en la serie instalada. Refresh se ejecuta
mediante operación autorizada, acotada y con estado observable; ACL de lectura
en el reporte y reglas propias según security.md. Invalidar caché relevante en
el Environment que siga leyendo después del refresh.
