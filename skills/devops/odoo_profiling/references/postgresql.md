# PostgreSQL

Observar pg_stat_activity, locks y estadísticas con rol de diagnóstico autorizado.
pg_stat_statements necesita preload/configuración y extensión apropiados; CREATE
EXTENSION solo no garantiza disponibilidad. No cambiar configuración como lectura.

EXPLAIN ANALYZE ejecuta sentencia; trabajar sobre copia para cargas pesadas/DML.
Analizar estimadas/reales, loops, buffers, spills y waits. Seq scan puede ser correcto.
No asumir que un índice compuesto elimina todo filtro ni imponer 50ms universal.
Probar caché fría/caliente sin llamar a la segunda el único tiempo "real".
