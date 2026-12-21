---
name: odoo-transactions
description: How Odoo handles database transactions, when to use savepoints to isolate failures, the no-cr.commit() rule, retry patterns for UniqueViolation, and cache invalidation after raw SQL writes.
---

# Odoo Transactions

Test interruption between the database write and an external side effect. Reopen the record in a
fresh transaction and repeat the operation. Require consistent references, bounded retries and a
way to reconcile incomplete operations before deleting recoverable data.

Consultar solo las referencias necesarias. Los ejemplos declaran series y requisitos;
revisión de fuente no equivale a ejecución en una base Odoo.

- [Revisión transaccional](references/anti-patterns.md)
- [Flush, invalidación y recomputación](references/cache-invalidation.md)
- [Duplicados, serialización y deadlocks](references/error-handling.md)
- [Bloqueos](references/locking.md)
- [Savepoints](references/savepoints.md)
- [Transacciones](references/transaction-model.md)

Para fallos o rendimiento inesperado consultar devops/odoo_debugging.
