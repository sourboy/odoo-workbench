# Triaje por síntoma

| Síntoma | Evidencia y prueba discriminante |
| --- | --- |
| Fallo al instalar o actualizar | Primera excepción del loader, addon que resuelve `addons_path`, depends, orden data, imports y versión instalada. Separar instalación limpia de upgrade desde la versión anterior con datos. |
| ParseError, XPath o campo de vista inválido | XML ID, modelo y arquitectura final tras herencia. Inspeccionar la vista activa y las condiciones de grupos. En 17 cambian modificadores; en 18 la lista pasa de tree a list. |
| AccessError o dato que cambia por compañía | Repetir con el usuario real y sus compañías activas. Distinguir ACL por operación, reglas de registro, acceso a campos y consistencia de relaciones. Probar otra compañía y un usuario con menos permisos. |
| Valor obsoleto tras compute o SQL | Seguir depends, contexto y valores fuente. Separar recomputación, flush, caché y snapshot. Ver si aparece con una transacción nueva antes de culpar a la caché. |
| Expected singleton o fallo solo en carga | Identificar el recordset y contrato del caller. Reproducir con cero, uno o varios registros cuando corresponda. `ensure_one` es correcto solo si la operación es individual. |
| Funciona en shell pero falla en UI | Comparar usuario, contexto, valores enviados y MRO. Un formulario ejecuta defaults/onchange y puede tener campos distintos al ORM directo. |
| Error OWL o de assets | Recoger el primer error JS y el RPC correlacionado, incluyendo el cuerpo de error. Comprobar bundle, plantilla y versión real de OWL. Usar `debug=assets` en desarrollo y retestar el bundle normal. |
| Totales de reporte discrepantes | Comparar con igual usuario, dominio, grano, compañías, moneda y corte. Probar fan-out del join y conciliación por grupo; validar también descarga y adjuntos. |
| Procesamiento parcial, duplicado o bloqueado | Registrar identidad de negocio, estado, inicio/fin de cada intento y checkpoint. Distinguir cola sin runner, espera de lock, fallo de trabajo y efecto remoto confirmado. |

Comprobar la implementación que el registry cargó. Si hay varios overrides,
seguir el MRO efectivo y usos de `super()`; el addon que aparece en un traceback
puede estar recibiendo datos que otro creó. Con OCA, comparar con el upstream
de la misma serie y buscar el test o cambio correspondiente antes de mantener
un parche local. Un incidente upstream parecido es una pista.

Odoo shell abre un Environment real. El rollback de PostgreSQL no revierte una
llamada a un servicio externo. Registrar identificadores de correlación
anonimizados, fase, cantidades y duración. Evitar payloads, secretos y SQL con
valores personales en los informes.

Fuentes de referencia para 18.0. Contrastar otras series con su documentación y
su código instalado.

- [Vistas Odoo](https://www.odoo.com/documentation/18.0/developer/reference/user_interface/view_architectures.html)
- [Seguridad Odoo](https://www.odoo.com/documentation/18.0/developer/reference/backend/security.html)
- [Reglas multiempresa](https://www.odoo.com/documentation/18.0/developer/howtos/company.html)
