# Bundles y temas

Registrar archivos en assets del manifest, en bundle backend/frontend/reporte que
realmente se carga. No asumir que prod_only es lazy ni nombres de bundles iguales
en todas las series. Leer manifest de web instalado. No tokens --OrbitField-* ni
variables SCSS sin definición presentados como Odoo estándar.

Reutilizar variables encontradas en la rama; probar tema claro/oscuro y RTL reales.
Prefers-color-scheme del SO no siempre coincide con tema del cliente. Evitar
selectores globales y doble import Bootstrap. Informe PDF tiene motor independiente.
