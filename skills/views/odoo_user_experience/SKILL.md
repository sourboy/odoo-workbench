---
name: odoo-user-experience
description: Diseñar y revisar experiencia de usuario en módulos Odoo con vistas, menús, widgets nativos, notificaciones y pruebas de tareas reales.
---

# Experiencia de usuario nativa en Odoo

Extrae del plan una tarea del usuario y pruébala desde su menú real con permisos mínimos. Incluye
lista vacía, validación fallida, recuperación y vuelta al resultado tras guardar. Cuenta pasos y
comprueba teclado, móvil y textos traducidos. Si el usuario debe adivinar cómo recuperarse, corrige
el flujo antes de añadir decoración.

Antes de generar una vista, definir **usuario, tarea principal, dato que
necesita encontrar y resultado observable**. Elegir una pantalla nativa de la
serie como referencia funcional. Conservar barra de control, breadcrumbs,
búsqueda, comportamiento de formularios y vocabulario del resto del ERP.

1. **Entrada.** Si es una extensión, ubicarla en el menú o registro existente.
   Crear una app raíz si habilita una tarea independiente. Separar operación,
   reportes y configuración cuando sean recorridos distintos.
2. **Trabajo diario.** Abrir con lista y búsqueda para operaciones densas.
   Para estados de pipeline elegir kanban si mover una tarjeta es una acción
   válida. Para análisis abrir con un resultado agregado y filtros acotados.
3. **Detalle.** Usar formulario con título reconocible, campos frecuentes
   primero y acciones según estado. En el header, mostrar una acción primaria
   clara cuando exista. En pestañas, agrupar detalle secundario. Añadir chatter
   si hay seguimiento o colaboración que el usuario vaya a necesitar.
4. **Feedback.** Confirmar éxitos breves sin cortar el trabajo. Para errores
   corregibles, dejar el formulario en contexto e indicar qué cambiar.
   Para procesos largos mostrar estado persistente y resultado recuperable.
5. **Revisión.** Probar el recorrido de menú a resultado con usuario real,
   teclado, pantalla estrecha y datos representativos. Verificar también vacío,
   error, permisos reducidos y espera. Acordar qué se medirá en listas grandes
   y reportes concurrentes.

Antes de escribir XML, ejecutar `odoo-dev ux "tarea" -v SERIE --local` si está
registrada la fuente. En MCP usar `get_development_blueprint` con `view_type`,
`widget` y `field_type` cuando corresponda. Leer la
[matriz de widgets y distribución por módulo](references/widgets-por-version.md)
y los [patrones de navegación nativos](references/native-views.md).
Contrastar modelo, XML ID y permisos del proyecto antes de heredar una vista.
Consultar [notificaciones, errores y jobs](references/feedback.md) para cada
resultado y [evaluación UX](references/review.md) antes de entregar.
Los componentes Owl y addons web requieren una brecha funcional y comprobación
de compatibilidad. Las vistas y menús restringidos deben acompañarse de ACL,
reglas y comprobaciones en las acciones.

Consulta los [casos de importes largos y tablas en pantallas estrechas](references/importes-grandes.md) cuando coincida el síntoma.

Para sitio web público, landing, tema o portal de clientes, usar `views/odoo_website_design`: paleta, distribuciones y auditoría del sitio.
