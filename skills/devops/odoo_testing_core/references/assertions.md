# Aserciones y medición

Afirmar resultados de negocio, no solo recordset truthy. Pruebas de seguridad con
usuario restringido y operación concreta que la regla deniega; no asumir que un
vendedor no puede crear venta de otro sin inspeccionar reglas.

assertQueryCount depende de serie, warmup, usuario y flush; leer helper de rama.
No dar presupuestos universales 1–2 queries ni presentar el mismo helper como dos
modos strict/relaxed. Medir baseline reproducible y regresión N vs 2N.

freeze_time requiere dependencia de test instalada, no external_dependencies de
producción solo por usarla en tests. Para duración usar benchmark con reloj
monotónico, dataset y concurrencia fijados; no assertExecutionTime inventado.
