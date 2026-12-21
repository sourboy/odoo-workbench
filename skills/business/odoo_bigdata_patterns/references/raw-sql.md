# SQL: límites explícitos

SQL directo omite ACL, reglas de registros y lógica de negocio. Un filtro de
compañía o una lista de IDs proporcionada por el cliente no valida autorización.
`ir.rule.domain_get` no devuelve una lista de IDs autorizados: no usar intersecciones
con ese resultado. Preferir ORM para datos interactivos bajo permisos de usuario.

Para un modelo SQL de reporte: ACL de lectura y reglas propias, dimensiones de
seguridad conservadas en el grano, IDs estables. No insertar `env.uid` en la
creación de una vista compartida. Las reglas fuente no se heredan al reporte.
Probar usuarios restringidos, grupos y compañías; si no puede conservarse el
alcance autorizado, cambiar diseño antes de exponer el reporte.

Parametrizar valores; componer identificadores con API SQL segura de la serie.
Antes de consultas dependientes de cambios pendientes, hacer flush de campos
relevantes. SQL DML es excepcional (p. ej. migración controlada): además de
autorización e invariantes, requiere flush previo, invalidación específica y
notificación `modified` para recomputaciones según API de la serie. Invalidar
caché por sí solo no ejecuta lógica de negocio. No publicar recetas genéricas
para cambiar state por SQL ni usar sudo para corregir permisos.
