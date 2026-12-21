# Verificación de PostgreSQL 17 y Odoo

Comprobar la configuración cargada y el límite efectivo del contenedor.
Para conectar desde Odoo a un PostgreSQL dedicado, confirmar host y puerto de
la red privada, rol y autenticación, TLS cuando corresponda, base seleccionada,
acceso a filestore y una consulta simple desde el mismo entorno de aplicación.
Revisar si el archivo está montado, incorporado a la imagen o sobrescrito por
argumentos u otra configuración. Tratar las direcciones y credenciales como
datos del entorno.

## Inventario efectivo

<!-- odoo-example: {"versions":[18],"level":"source-reviewed","requires":"Ejecutar como consulta diagnóstica en PostgreSQL 17 detrás de Odoo 18. La consulta depende de PostgreSQL, no de la API ORM. Confirmar el rol autorizado."} -->
```sql
SELECT name, setting, unit, source, context, pending_restart
FROM pg_settings
WHERE name IN (
    'max_connections', 'shared_buffers', 'effective_cache_size',
    'work_mem', 'hash_mem_multiplier', 'maintenance_work_mem',
    'autovacuum_work_mem', 'autovacuum_max_workers',
    'max_parallel_workers_per_gather', 'max_wal_size',
    'synchronous_commit', 'wal_level'
)
ORDER BY name;
```

`context` informa dónde se puede cambiar un parámetro. `pending_restart` puede
indicar que la recarga detectó un cambio que requiere reiniciar. Comparar el
valor activo con la configuración propuesta. Las variables por sesión o rol
pueden dar resultados distintos a los que observa una sesión de administración.

## Carga, conexiones y temporales

<!-- odoo-example: {"versions":[18],"level":"source-reviewed","requires":"PostgreSQL 17 detrás de Odoo 18. pg_stat_database expone contadores acumulados. Tomar dos muestras con el mismo stats_reset y analizar deltas en el intervalo."} -->
```sql
SELECT numbackends, temp_files, temp_bytes, deadlocks, stats_reset
FROM pg_stat_database
WHERE datname = current_database();
```

`numbackends` cuenta los backends conectados a esa base en el momento de la muestra. Para separar ocupación, espera y consultas activas, consultar
`pg_stat_activity` filtrando por `backend_type`, estado y eventos de espera.
Para atribuir temporales y tiempo a consultas repetidas, usar
`pg_stat_statements` si está disponible. Requiere cargar la librería según la
serie y crear la extensión en la base donde se consulta. Comparar deltas de
llamadas, tiempo total, bloques temporales y lecturas en el mismo intervalo.
Las estadísticas y los logs pueden requerir acceso específico. Evitar exportar
consultas con información de clientes.

## Distinguir fallas que se parecen

| Señal | Prueba y decisión |
| --- | --- |
| El worker Odoo desaparece al exportar | Correlacionar logs Odoo, estado de salida y eventos de memoria del contenedor. Medir filas y memoria de ORM, serialización y render por separado. |
| PostgreSQL indica que el segmento de memoria compartida no crece | Verificar espacio efectivo de `/dev/shm` y el plan paralelo. Ajustar el tamaño y la concurrencia según evidencia, dentro del límite total del contenedor. |
| PostgreSQL genera muchos temporales | Atribuirlos a la consulta, tamaño, plan y concurrencia. Comparar filtros, agregación, sort/hash, estadísticas e índices antes de aumentar memoria global. |
| Odoo espera conexión o PostgreSQL rechaza sesiones | Correlacionar pools por proceso, sesiones ocupadas, transacciones largas y permisos de conexión. Evitar subir pool y techo a la vez sin medir. |
| El volumen de WAL sube al replicar | Correlacionar tamaño/ritmo de WAL y atraso por slot. Comprobar consumidor, lag y espacio libre antes de tocar configuración. |

Validar cada cambio de configuración con una copia de seguridad restaurable y
el escenario que lo motivó. Comparar un cambio por vez en staging, verificar
valor efectivo, repetir prueba y registrar regresiones. Probar timeouts y
presión de memoria bajo carga con tráfico realista y efectos externos aislados.

- [PostgreSQL 17, pg_settings](https://www.postgresql.org/docs/17/view-pg-settings.html)
- [PostgreSQL 17, estadísticas](https://www.postgresql.org/docs/17/monitoring-stats.html)
- [PostgreSQL 17, pg_stat_statements](https://www.postgresql.org/docs/17/pgstatstatements.html)
- [Docker, límites de memoria](https://docs.docker.com/engine/containers/resource_constraints/)
