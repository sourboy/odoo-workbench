# Duplicados, serialización y deadlocks

Un IntegrityError deja la transacción abortada salvo rollback a un savepoint que
englobe la operación. Capturar UniqueViolation fuera del savepoint y verificar
constraint_name si se espera exactamente ese conflicto; no convertir cualquier
IntegrityError en "ya existe". Una búsqueda posterior puede no ver un commit de
otra transacción bajo el snapshot actual.

Para 40001/40P01 dejar que el límite transaccional apropiado del framework/runner
reintente con entorno nuevo; no bucles con sleep y ROLLBACK dentro de un método.
Reintentar toda la unidad idempotente, con límite y observabilidad. No repetir un
cobro remoto sin clave idempotente. Probar dos conexiones reales, no dos recordsets
en el mismo cursor. Un test TransactionCase no demuestra seguridad concurrente.
