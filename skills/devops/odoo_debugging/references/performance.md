# Rendimiento y grandes volúmenes

Acotar operación, N total y N tocado, selectividad, joins, campos, usuario/reglas,
compañías, concurrencia, cache frío/caliente y frescura. Reproducir con distribución
representativa; datos uniformes pequeños ocultan problemas de planner y fan-out.

Distinguir: muchas consultas (N+1), una consulta costosa (plan/I/O), locks, Python,
serialización, archivo completo en memoria, RPC/payload o destino externo.
El profiler tiene overhead. EXPLAIN ANALYZE ejecuta consulta, incluido DML; usar
copia/entorno adecuado. No imponer índice si seq scan es óptimo.

Experimentos: N y 2N para crecimiento de queries; límite de campos; una agregación
por lote; plan con índice candidato; job por página y memoria pico. Para exports,
medir también BytesIO/base64/attachment, no solo query. Para CDC medir watermark,
lag, duplicados, borrados y conciliación; write_date no garantiza capturar todo.

Aceptar cambio solo con mismos resultados/permisos y mejora reproducible frente
al presupuesto. No cambiar store/depends, chatter o acciones para aparentar rapidez.

## Secuencia de medición

1. Medir latencia y memoria sin profiler. Desglosar tiempo de SQL, Python,
   espera/capacidad del worker y servicios externos. Repetir en frío y caliente
   si afecta al síntoma.
2. En una ejecución acotada, usar el profiler de la serie. El colector SQL
   añade coste por consulta; el periódico ayuda a localizar tiempo Python o
   espera. Comparar la mejora con el profiler apagado.
3. Para SQL, empezar con EXPLAIN estimado. Solo en entorno controlado ejecutar
   EXPLAIN con ANALYZE sobre la consulta representativa. Comparar filas
   estimadas/reales, loops, buffers y ordenación o hash en disco según versión.
   Medir coste de escritura y almacenamiento si el arreglo añade índices.
4. Para exportación, medir tiempo hasta primer resultado y final, memoria máxima,
   tamaño y acceso del archivo. Para jobs, comparar espera en cola, duración,
   tasa de fallo y duplicados al reintentar. Conservar periodo, carga,
   configuración y muestra de datos en el resultado.

- [Odoo 18.0, profiler y medición](https://www.odoo.com/documentation/18.0/developer/reference/backend/performance.html)
- [PostgreSQL 17, EXPLAIN](https://www.postgresql.org/docs/17/sql-explain.html)
