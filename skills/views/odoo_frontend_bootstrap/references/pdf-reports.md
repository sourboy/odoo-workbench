# PDF no es el navegador

Verificar binario/motor real. wkhtmltopdf tiene soporte limitado para CSS moderno;
no asumir flex/grid, CSS vars, sticky o dark mode. Preferir estilos compilados,
tabla/bloques para alineación crítica, tamaños de impresión y saltos de página.
No garantizar que row/col siempre se convierten a floats: comprobar bundle real.
Renderizar PDF y revisar páginas, fuentes, headers, márgenes y múltiples registros.
Un heurístico por ruta report/ no detecta todos los assets de reportes.
