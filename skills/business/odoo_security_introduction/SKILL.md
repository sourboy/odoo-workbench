---
name: odoo-security-introduction
description: ACL, reglas y grupos Odoo por versión; proteger RPC, campos y modelos de reporte.
---

# Seguridad

Con `odoo-dev security RUTA -v 19 --json` prioriza ACL globales de escritura, elevaciones y
posibles fugas en logs. En una copia prueba lectura y modificación por rol, compañía y propietario,
incluida la operación directa sobre el modelo. Confirma que el rechazo deja intactos los datos. No
pegues secretos ni logs en la respuesta.

En 15–19, ACL concede operaciones (permisos aditivos entre grupos); 0 no revoca un permiso
concedido por otra ACL. Reglas limitan registros: globales intersectan y reglas de
grupos se unen bajo ese límite. Una regla con perm_write=False NO deniega write:
no participa en esa operación. Sudo omite estos controles. Ausencia de regla no
implica denegación si ACL ya permite la operación.

15–18: res.groups.category_id. 19–20.0: res.groups.privilege_id y
res.groups.privilege.category_id; no copiar category_id directo en grupos de 19–20.0.
Un grupo simple sin categoría funciona como base de permisos:

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Cargar antes de ACL que referencia este grupo; categorías/privilegios según serie."} -->
```xml
<record id="group_analytics_reader" model="res.groups">
    <field name="name">Analytics reader</field>
    <field name="implied_ids" eval="[(4, ref('base.group_user'))]"/>
</record>
```

<!-- odoo-example: {"versions": [15, 16, 17, 18, 19], "level": "source-reviewed", "requires": "Modelo analytics.event y grupo del ejemplo registrados en mismo addon; añadir reglas de compañía/propietario."} -->
```csv
id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink
access_analytics_event_reader,Analytics read,model_analytics_event,group_analytics_reader,1,0,0,0
```

Definir ACL para wizards y modelos persistentes según finalidad. Grupos en campos
Python restringen acceso; groups/invisible en XML o menús solo UI. Métodos públicos
requieren validación antes de efectos, incluidas llamadas externas. SQL y warehouses
no heredan reglas origen. Un agregado puede revelar datos aun sin mostrar líneas.
Probar usuario lector/escritor/sin grupo, grupos combinados, RPC, export y compañías.


## Odoo 20.0, acceso con dominio

En esta serie el scaffold carga `security/ir.access.csv`. Una fila con
grupo concede las operaciones indicadas en el dominio. Una fila sin grupo
es una restricción. Revisar la combinación de permisos de todos los grupos
antes de migrar una ACL y su regla. El nombre técnico del modelo va en
`model_id` y el XML ID del grupo en `group_id/id`.

<!-- odoo-example: {"versions":[20],"level":"source-reviewed","requires":"Archivo security/ir.access.csv cargado por manifest; analytics.event pertenece a compañía y el grupo ya está declarado."} -->
```csv
id,name,model_id,group_id/id,operation,domain
access_analytics_event_reader,Analytics read,analytics.event,group_analytics_reader,r,"[('company_id', 'in', company_ids)]"
```

Probar el mismo acceso con compañías activas distintas y con usuarios sin
grupo, con varios grupos, y con permisos de escritura o borrado si aplican.
