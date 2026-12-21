# Transacciones

Odoo y el runner gestionan commit/rollback. No hacer commit ni rollback manual en
métodos de negocio o queue_job. TransactionCase revierte; NO confirma al terminar.
Un savepoint no crea un checkpoint durable ni revierte efectos externos.
Un commit manual no "muestra datos sin confirmar": confirma cambios y rompe atomicidad.

15–17: un lote acotado por cron/job. 18: revisar _notify_progress. 19 dispone de
_commit_progress para el contexto cron; no copiar esa excepción a botones/jobs.
Integraciones externas requieren idempotencia/outbox, no asumir transacción distribuida.
