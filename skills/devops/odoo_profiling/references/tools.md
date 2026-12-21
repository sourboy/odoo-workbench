# Herramientas

Profiler Odoo para SQL/stacks, py-spy para muestrear PID correcto y tracemalloc para
asignaciones Python en experimento controlado. Cada herramienta tiene overhead y
requisitos distintos; workers=0 es facilidad local, no requisito universal.

tracemalloc no mide toda RAM nativa/RSS. No instalar o adjuntar a procesos de otro
entorno sin identificar objetivo. Limitar duración, retirar instrumentación y no
registrar credenciales, tokens, adjuntos o todos los parámetros RPC.
