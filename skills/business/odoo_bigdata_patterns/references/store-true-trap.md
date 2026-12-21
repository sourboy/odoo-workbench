# Coste de campos calculados almacenados

`store=True` permite búsquedas/agregación, a cambio de almacenamiento y recomputación.
No existe un límite universal de filas ni un bloqueo advisory obligatorio por
cada campo almacenado. Medir fan-out de dependencias, frecuencia de escritura,
consultas por compute, tiempo de instalación/backfill y bloqueo observado.

Conservar dependencias completas: quitarlas para acelerar produce valores obsoletos.
Agrupar consultas en compute y usar recordsets; no añadir índices a todos los
campos por defecto. Si la frescura puede relajarse, un snapshot explícito con fecha
de actualización puede ser mejor; no presentarlo como valor en tiempo real.

Validar creación, cambios en dependencias, cargas masivas, actualización del addon
y exactitud de resultados frente al cálculo original con datos representativos.
