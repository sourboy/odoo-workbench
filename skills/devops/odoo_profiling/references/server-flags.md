# Flags de diagnóstico

Usar --help del ejecutable objetivo. --log-sql y --log-level=debug_sql habilitan
logs SQL; limitar tiempo y destino porque pueden contener parámetros sensibles.
--log-db almacena logs en DB, NO imprime configuración de conexión.
--dev=xml no habilita por sí mismo el profiler. No existe receta --max-cron-time
universal; comprobar limit-time-real-cron de la serie.

workers=0 facilita depuración local en un proceso; no es requisito de py-spy para
adjuntar a un worker real. No cambiar workers/timeouts de producción como primer
paso. Registrar PID, DB y petición; no bloquear worker compartido con breakpoint.
