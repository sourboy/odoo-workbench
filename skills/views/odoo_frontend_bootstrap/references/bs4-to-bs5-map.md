# Migración BS4 → BS5

15: preservar clases/atributos válidos BS4. 16+: revisar data-bs-toggle/target,
ms/me/ps/pe, fw-bold, text-start/end y btn-close contra bundle de rama exacta.
No sustituir strings a ciegas dentro de templates de PDF o código de terceros.
El auditor marca candidatos por regex; revisar contexto, no aplicar fix automático.
No habilitar un modal Bootstrap directo en OWL si el Dialog nativo resuelve el caso.
