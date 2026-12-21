# Registro de investigación

- Serie/commit Odoo y addons, edición, PostgreSQL, entorno y dependencia relevante.
- Síntoma y comportamiento esperado; pasos mínimos y frecuencia.
- Usuario/grupos/compañías/contexto anonimizado; tamaño total/tocado.
- Primera excepción causal, SQLSTATE o error RPC; correlación y timestamps.
- Hipótesis, evidencia a favor/en contra y experimento que la distingue.
- Resultado del experimento y siguiente decisión.
- Causa confirmada o incertidumbre restante; mitigación separada de solución.
- Test que falla antes y pasa después; comandos, resultados y pruebas no ejecutadas.
- Concurrencia/retries, permisos, efectos externos y rendimiento si aplican.
- Cambio mínimo y alcance; retirar instrumentación temporal; fuente/commit consultado.

No introducir secretos, tokens, datos del cliente o métricas inventadas. "No
reproducido" no equivale a "arreglado" ni "fuente revisada" a "validado en producción".

Cuando la causa o el arreglo pertenezcan a OCA o a otro proveedor, enlazar
repositorio, rama y commit. Registrar si se verificó un parche publicado, si se
reprodujo contra la revisión instalada y qué brecha justifica mantener un cambio local.
