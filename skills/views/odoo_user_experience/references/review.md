# Revisión de UX antes de entregar el módulo

Registrar el usuario, el objetivo, el dato de entrada y el resultado observable.
Usar una base de prueba con registros de ejemplo, compañías y permisos
representativos. Los siguientes controles se adaptan al flujo y los riesgos.

- **Encontrar y navegar.** Abrir desde el menú correcto, encontrar el registro
  con un filtro, abrir detalle y volver. Comprobar usuario con menos permisos.
- **Crear o resolver.** Elegir la acción principal, detectar qué falta y
  completar la operación. Al guardar, confirmar un resultado comprensible.
  Probar estados vacío, espera, error y éxito.
- **Accesibilidad.** Completar el camino usando teclado con foco visible.
  Verificar etiquetas, orden de foco, contraste y estados sin depender de color.
  En diálogo, comprobar cierre y retorno de foco.
- **Pantallas estrechas.** Verificar campos principales, botones y filtros.
  Evitar que las acciones queden fuera de alcance a causa de columnas extensas.
- **Carga.** Probar una lista y un reporte bajo volumen realista. Verificar
  consultas y tamaño de respuesta. Para jobs, comprobar estados y descarga sin
  bloquear la sesión. Registrar mediciones con la configuración de prueba.
- **Evidencia.** Si se automatiza, usar el tour/HttpCase disponible en la serie,
  o Playwright cuando el proyecto lo tenga. Esperar una condición observable
  como guardar o mostrar el resultado. Reportar qué se ejecutó en navegador y
  qué quedó solo revisado en XML/Python.

Las guías investigadas aportan métodos aplicables. De Anthropic se toma la
revisión del diseño contra el trabajo del usuario. UI UX Pro Max,
anti-slop-design y agents-frontend-rules aportan jerarquía de acciones y revisión
de accesibilidad. En el backend Odoo se usan estas ideas dentro de su sistema de
vistas y componentes, con los recursos y estilos ya instalados. No se requiere
instalar esos paquetes ni trasladar su estilo visual al ERP.

- [Anthropic frontend-design](https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md)
- [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill)
- [anti-slop-design](https://github.com/wwewtech/anti-slop-design)
- [agents-frontend-rules](https://github.com/romanveselovski/agents-frontend-rules)
- [W3C, foco visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html)
- [Odoo 18, pruebas](https://www.odoo.com/documentation/18.0/developer/reference/backend/testing.html)
