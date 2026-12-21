# Importes largos en QWeb y vistas de Odoo · large-amounts

Una corrección histórica de un portal Odoo 18 ajustó tarjetas y tablas que
perdían legibilidad al mostrar importes grandes en pantallas estrechas.

- Probar cero, negativos, un importe de once dígitos enteros y los decimales
  de cada moneda. Añadir descripciones largas y una moneda secundaria.
- Comprobar en escritorio y móvil que el signo, la moneda y los decimales no
  se solapan ni desaparecen. Comparar tarjeta, detalle, total y exportación.
- Preferir formato monetario nativo con la moneda correcta. Reordenar los
  elementos secundarios cuando falta ancho. Una tabla puede requerir su propio
  desplazamiento horizontal, sin desplazar toda la página.
- Entrar desde el menú con el rol real, filtrar, abrir, guardar si corresponde
  y reabrir. Repetir con otro rol y comprobar el límite entre compañías.

La prueba de navegación de la plantilla comprueba un flujo de ejemplo.
Para concluir que se resolvió el defecto visual hay que probar el portal real
con los importes límite en una copia autorizada.
