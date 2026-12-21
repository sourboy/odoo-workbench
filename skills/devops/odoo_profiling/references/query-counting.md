# Consultas

El profiler integrado existe ya en Odoo 15, no empieza en 17. Consultar
odoo.tools.profiler de la serie. Activar solo collectors necesarios y medir su
overhead. Usar un caso representativo y comparar consultas/tamaño del conjunto.
assertQueryCount funciona según warmup/flush y usuario del helper concreto:
no presupuestos universales ni recetas que cuentan un search vacío de datos.

Para N+1 ejecutar N y 2N con fixtures controladas, distinguir tiempo SQL, Python,
locks e I/O. Mantener resultados/permisos equivalentes. Guardar perfil sin secretos.
