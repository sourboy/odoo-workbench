# Seguridad de modelos SQL de reporte

La consulta de una vista no hereda ACL ni reglas de sus tablas fuente. El acceso
ORM al modelo `_auto=False` sí aplica los permisos y reglas de ese modelo.
Nunca insertar env.uid en CREATE VIEW: la definición es compartida por usuarios.

Definir ACL de solo lectura para el grupo funcional y reglas del reporte. Mantener
company_id en el grano y filtrar compañías activas autorizadas con company_ids.
No confundir todas las compañías asignadas al usuario con las activas del contexto.
Si el origen tiene reglas por vendedor/equipo/propietario, evaluar cómo preservar
ese alcance en agregados; una regla de compañía sola puede filtrar insuficientemente.

Probar lectura, agrupación, exportación y drill-down como usuarios restringidos y
con varias compañías. El SQL directo sigue omitiendo estas reglas. No resolver
fallos con sudo ni exponer dominios/IDs del cliente como autorización.
