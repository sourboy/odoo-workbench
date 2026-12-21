---
name: odoo-reports
description: Reportes QWeb PDF/HTML acotados con acciones nativas, permisos y verificación de render.
---

# QWeb report

Rastrea la acción, plantilla y consumidor de cada campo con `graph impact`. Si usas `t-call`,
expresiones dinámicas o un contexto personalizado, confírmalo con un render real. Compara salida
vacía, una fila y un caso voluminoso contra el control por compañía, moneda y fecha, con usuario
autorizado y denegado.

Una acción ir.actions.report enlaza modelo y template. report_action conserva la
integración nativa. Métodos privados _render* cambian firmas: comprobar la rama,
no llamar _render_qweb_pdf con receta universal. HTML correcto no garantiza PDF.

## Reporte mínimo de contactos

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Addon llamado analytics_demo, depends base/web; validar PDF con binario de la serie y alcance del usuario."} -->
```xml
<odoo>
    <template id="report_contact_names">
        <t t-call="web.html_container">
            <t t-foreach="docs" t-as="o">
                <t t-call="web.external_layout">
                    <div class="page"><span t-field="o.name"/></div>
                </t>
            </t>
        </t>
    </template>
    <record id="action_report_contact_names" model="ir.actions.report">
        <field name="name">Contact names</field>
        <field name="model">res.partner</field>
        <field name="report_name">analytics_demo.report_contact_names</field>
        <field name="report_type">qweb-pdf</field>
        <field name="binding_model_id" ref="base.model_res_partner"/>
    </record>
</odoo>
```

Para _get_report_values personalizado devolver doc_ids/doc_model/docs si se necesitan;
no asumir que browse autoriza docids. Verificar permisos antes de preparar agregados
externos. Procesar conjuntos acotados; millones de líneas no son un PDF interactivo.
Definir moneda/grano, formatos t-field y traducción. No recalcular consultas por fila
en template. Probar múltiples registros, compañía, traducciones, headers, saltos de
página y acceso al attachment almacenado. Evitar caché de reporte si los datos deben
actualizarse o si el resultado depende de un alcance de usuario distinto.
