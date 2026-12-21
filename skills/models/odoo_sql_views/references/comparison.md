# Compute, vista y snapshot

Compute almacenado: frescura por dependencias correctas, coste en escritura/backfill.
Vista: evalúa consulta al leer, coste en lectura, índices en tablas origen.
Materialización/resumen: almacena resultados y necesita refresh, monitorización y
frescura explícita. Ninguna gana siempre ni tiene límite universal 10K/50K filas.

ACL y reglas del modelo aplican al leerlo por ORM; reglas fuente no se heredan.
SQL directo las omite. Elegir por coste medido, invariantes y alcance de autorización.
No existe refresh_recordset como API de recarga universal.
