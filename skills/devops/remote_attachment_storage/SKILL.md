---
name: remote-attachment-storage
description: Evaluar almacenamiento remoto de adjuntos en Odoo verificando el proveedor, la versión y la integridad de las copias.
---

# Adjuntos remotos en Odoo

Identifica qué complemento controla el almacenamiento y comprueba su versión,
manifiesto y dependencias. Verifica el formato de `store_fname`, la caché,
la recolección de archivos y las reglas de migración. Documenta cómo se
autentica el servicio sin copiar credenciales, rutas reales ni URLs firmadas.
Evita borrar o migrar archivos durante el diagnóstico.

Realiza la prueba de restauración en un entorno aislado. Comprueba la huella
del archivo y la lectura desde Odoo con usuarios autorizados y no autorizados.
Valida expiración, límites de descarga y aislamiento entre compañías.
