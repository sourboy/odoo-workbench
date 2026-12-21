# Evaluar lo existente antes de crear un addon

Traducir el objetivo en operaciones concretas y criterios de aceptación.
Confirmar serie, edición, dependencias y permisos del entorno. Buscar por
capacidad en español e inglés y por nombre técnico cuando se conozca.

1. **Instalado o nativo.** Revisar configuración y código disponible del stack.
   Buscar acciones, modelos y extensiones que ya cubran el caso. Comparar el
   comportamiento con el usuario y la edición objetivos.
2. **OCA y comunidad.** Usar `find_existing_addons` con la serie exacta como
   primera búsqueda. Examinar el área funcional en OCA, y las fichas de Odoo
   Apps y repositorios del proveedor para otras propuestas. Ampliar la
   búsqueda con sinónimos y requisitos, incluso si el catálogo devuelve cero.
3. **Filtrar cada candidato.** Verificar rama, commit, versión e installable
   del manifiesto, licencia declarada del addon, dependencias directas y
   transitivas, edición, soporte y entorno de despliegue. Leer código,
   README, issues de la serie y CI relevante. Una entrada de un índice,
   una rama existente, un PR sin fusionar o un badge no prueban instalación.
4. **Probar las brechas que cambian la decisión.** Validar en el stack meta
   las operaciones normales, restricciones por usuario/compañía, instalación,
   actualización y coste a volumen representativo. Para exportación,
   comparar memoria, autorización del archivo, conciliación y retención.
5. **Decidir con evidencia.** Presentar qué cubre cada opción, qué falta y
   cómo se probó. Preferir configurar o extender si cubre el objetivo con menos
   coste de mantenimiento. Si hace falta un addon nuevo, describir la brecha
   restante y el contrato de los componentes reutilizados.

Registrar el nivel de evidencia de cada alternativa. Una verificación de
manifiesto permite evaluar el addon. Una instalación confirma resolución y
carga. La adecuación al proyecto requiere sus pruebas funcionales y de carga.
Si no hay acceso a fuentes o entorno, indicar qué revisión está pendiente.

Para OCA, usar las convenciones y checks vigentes del repositorio de destino.
Las guías históricas ayudan a entender estructura y revisión; las firmas vienen
de la serie y del commit instalados.

- [Repositorios OCA](https://github.com/orgs/OCA/repositories)
- [Catálogo Odoo Apps](https://apps.odoo.com/apps/modules)
- [Guía de contribución OCA](https://github.com/OCA/odoo-community.org/blob/master/website/Contribution/CONTRIBUTING.rst)
- [Política de repositorios y madurez OCA](https://github.com/OCA/odoo-community.org/blob/master/website/Contribution/oca_repository_policy.rst)
