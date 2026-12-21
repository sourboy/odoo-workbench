# Cómo trabaja Odoo Dev por área

Puedes empezar por una tarea o revisar un cambio existente. La IA recibe la ruta de la skill que corresponde a cada etapa y hallazgo. Así puede leer la guía necesaria en ese momento sin cargar todo el catálogo.

## Un cambio de campo que rompe un reporte

Imagina que el equipo cambia `x_route_code` por `x_delivery_code` en un módulo y que otro sigue usando el anterior en una plantilla QWeb. El primer módulo puede funcionar aunque falle la impresión. Para ver qué revisar, sitúate en la raíz común de los addons y usa la serie real.

```bash
odoo-dev analyze . -v 19 --before ../addons-anteriores
```

Si ya tienes una base en Git puedes usar `--base HEAD` para contrastar el árbol de trabajo con el último commit. Para una rama ya confirmada elige el commit de partida real. Sin una base, el análisis describe el estado actual y deja pendiente la detección de retiradas. Para migrar entre series añade `--from-version` y conserva ambas fuentes.

1. Comprueba primero los hallazgos P0. En el ejemplo, el plan dirige la revisión a `business/odoo_module_interaction`. Consulta el símbolo antiguo en la base y su consumidor en la nueva revisión.
2. Verifica si el cambio requiere migrar datos. Genera el documento con un usuario autorizado y repite con otro que no deba verlo.
3. Ejecuta instalación y actualización en copias aisladas. Una prueba de instalación no cubre la actualización desde la revisión anterior. El análisis por sí solo deja la entrega bloqueada.

```bash
odoo-dev graph impact field:res.partner.x_route_code ../addons-anteriores -v 19 --depth 3
odoo-dev read business/odoo_module_interaction -v 19
odoo-dev security . -v 19 --strict --json
```

## Elegir el control necesario

| Situación | Qué obtiene la IA | Comprobación que sigue pendiente |
| --- | --- | --- |
| Módulo nuevo | `design` o `plan --full` proponen orden, skill y evidencia | Probar el recorrido mínimo, primero con un caso que falle |
| ORM y migraciones | `verify` contrasta símbolos y fuentes por serie | Confirmar carga efectiva, permisos y datos migrados |
| Reportes y vistas | El grafo conecta modelos, campos, XML, acciones, plantillas y algunas referencias OWL | Renderizar y probar con roles reales, incluidos estados vacíos |
| Gran volumen | El plan pide presupuestos y mediciones. Para ClickHouse incluye desfase y conciliación | Medir p95, memoria, consultas y bloqueos en una copia representativa |
| Seguridad | Python y ACL CSV se revisan también en `review`, `preflight` y `gate` | Probar denegaciones, reglas de registro y aislamiento por compañía |
| Entrega | `actions` prioriza por riesgo y `acceptance_cases` propone pruebas concretas | Adjuntar evidencia firmada del candidato en CI |

El plan conserva los pasos personalizados. `pendiente` señala controles ausentes del recorrido. Un valor vacío no significa que las pruebas hayan pasado. `security --strict` da salida de error también por avisos. Un posible secreto, un log o un uso de `sudo` requieren revisión. El control de entrega bloquea una ACL global de escritura o un análisis incompleto, y exige revisión de avisos. La política 2 cambia la huella de la evidencia respecto de la política anterior.

El mapa es estático. `EXTRACTED` indica una referencia leída y `INFERRED` una relación posible. Las consultas dinámicas, nombres de tabla personalizados, plantillas indirectas y dependencias fuera de la carpeta requieren comprobación adicional. La búsqueda inversa muestra hasta 120 relaciones y marca si se truncó. La cobertura cuenta módulos con estructura de pruebas detectable. No estima porcentaje de líneas ni casos superados.

## Opciones privadas

Por defecto el análisis trabaja en local y no escribe informes. Habilita únicamente las salidas que necesites. El siguiente ejemplo presupone una carpeta privada y una bóveda Obsidian existentes, fuera del proyecto y de Git.

```bash
odoo-dev analyze ./addons -v 19 --before ./anterior --workflow bigdata --record-count 300000 \
  --dashboard "$HOME/Informes/odoo-review-01.html" --obsidian "$HOME/Notas"
```

- El HTML funciona sin conexión. Permite seleccionar un símbolo, filtrar tipos y explorar consumidores y dependencias. Puede incluir nombres y rutas relativas del código. Mantenlo privado. Para persistir el grafo usa `graph build RUTA -v 19 --output ARCHIVO.json`. Usa destinos nuevos para repetir la exportación.
- La nota contiene solo información agregada, niveles y textos controlados. Una revisión idéntica reutiliza la misma nota. Verifica la sincronización de la bóveda. El flujo de aprendizaje de casos sigue separado y requiere revisión antes de publicar.
- Para añadir contexto documental usa `odoo-dev verify --model res.partner --addon base --field name -v 19 --context7 --json` o añade `--context7` a `analyze`. Necesita `CONTEXT7_API_KEY` en el entorno del proceso. No la escribas en el repositorio. Se solicita un tema genérico con la serie a la [biblioteca pública de Odoo](https://context7.com/odoo/documentation) mediante la [API de Context7](https://context7.com/docs/api-guide). El índice puede devolver otra versión. El contenido es informativo y nunca aprueba referencias locales ni cambia las skills.
- El grafo básico funciona con la instalación normal. `--graphify` añade agrupaciones locales mediante [Graphify](https://github.com/Graphify-Labs/graphify). El proceso recibe identificadores opacos y conexiones, con entorno reducido. Se ejecuta con los permisos del usuario. Instala esta dependencia opcional solo en equipos donde esté admitida.

```bash
python3.12 -m venv "$HOME/.local/share/odoo-dev/graphify"
"$HOME/.local/share/odoo-dev/graphify/bin/python" -m pip install --only-binary=:all: 'graphifyy==0.9.131'
odoo-dev graph build ./addons -v 19 --graphify
```

## Uso desde una IA

En MCP usa `get_development_blueprint(include_stages=true)` con tarea y versión. Después de editar pide `review_odoo_change(include_analysis=true)` con la ruta, versión y base. Lee la skill indicada por la acción prioritaria. Para consultar un símbolo usa `inspect_project` con `graph_target`, `odoo_version` y `project_path`. El servidor mantiene 31 herramientas de lectura. Las opciones que escriben archivos, consultan Context7 o ejecutan Graphify se eligen desde CLI.

El diseño por etapas adapta prácticas de [Agent Skills de Addy Osmani](https://github.com/addyosmani/agent-skills). El enfoque de contrastar cada riesgo con evidencia defensiva se inspira en [Strix](https://github.com/usestrix/strix). Se implementan controles locales específicos de Odoo. No se ejecutan ataques, escaneos remotos ni despliegues.
