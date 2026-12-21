# Medir y verificar

Reproducción con serie/commit, usuario, compañías, dataset y concurrencia; baseline
consultas/p95/RSS/locks. Hipótesis concreta y una modificación aislada. Volver a
medir y comprobar resultados exactos. Detener optimización al cumplir presupuesto.

No benchmark de 50ms en CI compartida sin control de entorno, no pytest directo
para TransactionCase sin loader, no reemplazar método de negocio por SQL para que
pase métrica. Integrar con devops/odoo_debugging para causa raíz y regresión.
