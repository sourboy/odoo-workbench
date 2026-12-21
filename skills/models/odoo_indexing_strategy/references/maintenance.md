# Mantenimiento

Estadísticas de uso dependen de periodo, reinicios y carga representativa. idx_scan=0
no autoriza DROP: comprobar constraints, replicación y consultas infrecuentes.
Revisar autovacuum/analyze, bloat medido y transacciones antiguas. VACUUM FULL y
REINDEX tienen costes/bloqueos distintos; no imponer calendario por un millón de filas.
Comandos de mantenimiento con ventana y plan operativo; diagnóstico primero.
