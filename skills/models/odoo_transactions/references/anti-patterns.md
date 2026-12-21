# Revisión transaccional

- No commits/rollbacks manuales en negocio/jobs; no excepciones genéricas silenciosas.
- Captura de errores DB fuera del savepoint y discriminada por constraint/SQLSTATE.
- Reintento con transacción nueva cuando corresponde; efectos externos idempotentes.
- Flush antes de SQL e invalidación/modified correctos para la serie y afectados.
- Sin bucles no acotados ni checkpoints que avancen antes de completar la unidad.
- Pruebas de fallo parcial, duplicado, concurrencia y aislamiento de compañías.
