# Checklist de reportes SQL

- ID único no nulo e identidad adecuada a la duración de referencias.
- Sin sumar monedas distintas; compañía y dimensiones de seguridad en el grano.
- ACL de lectura y reglas propias, probar usuarios restringidos y grupos combinados.
- No sudo ni browse posterior como sustituto de autorización del agregado.
- Inicialización/upgrade sin DROP CASCADE ciego ni commits en modelo.
- Frescura visible, refresh controlado y conciliación con fuente.
- No anunciar rendimiento por usar _auto=False: medir consulta y export completos.
