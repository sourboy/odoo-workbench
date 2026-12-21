# Medir, optimizar, detenerse

Identificar cuello de botella con perfil y dataset representativo. Reducir campos,
consultas repetidas y fan-out; evaluar índices con planes reales y coste de escritura.
No ejecutar EXPLAIN ANALYZE de DML en producción para investigar: ejecuta la sentencia.

Elegir soluciones según causa: jobs reducen latencia percibida pero no eliminan
trabajo; vistas SQL no precalculan datos; materializaciones agregan desfase y coste
de refresh; warehouse añade operación y autorización independiente.

## Checklist

- Resultado y permisos equivalentes antes/después.
- Medición de latencia, consultas, memoria y concurrencia con mismo dataset.
- Lotes reiniciables, efectos idempotentes, reintentos limitados y fallos visibles.
- Campos calculados conservan dependencias correctas.
- Reportes concilian por compañía/periodo/moneda y muestran fecha de corte.
- API confirmada en serie y dependencias instaladas; detener optimización al cumplir presupuesto.
