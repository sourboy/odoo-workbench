# Anti-patrones y correcciones

- Consulta por fila: agrupar/batchear y medir consultas, conservar prefetch.
- Cargar todos los IDs: paginación keyset; un limit aislado no procesa todo el conjunto.
- OFFSET sobre dominio mutable: cursor estable o estado pendiente e idempotencia.
- SQL para confirmar facturas/pedidos: mantener acciones de negocio y ORM.
- Quitar depends o tracking sin evaluar semántica: preservar exactitud y auditoría.
- Commit en modelo/job: dividir trabajo en unidades gestionadas por framework.
- Sudo, company_id o dominio del cliente como autorización: ACL/reglas del servidor.
- Agregado sin moneda/compañía/grano: contrato y conciliación antes de publicar.
- Llamar `_chunked` como si fuera API universal: implementar helper o verificar API.
- Declarar SQL más rápido por un millón de filas: medir filas tocadas y plan real.
