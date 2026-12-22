"""Small versioned addon fixture shared by MCP and the CLI."""
import re

from .guidance import major_version

DATA = ("security/groups.xml", "security/ir.model.access.csv", "security/item_rules.xml",
        "data/sequence.xml", "views/item_views.xml")
DATA_20 = ("security/groups.xml", "security/ir.access.csv", "data/sequence.xml", "views/item_views.xml")


def addon_file_paths(version: str) -> list[str]:
    data = DATA_20 if major_version(version) == 20 else DATA
    return ["__manifest__.py", "__init__.py", "models/__init__.py", "models/item.py",
            *data, "tests/__init__.py", "tests/test_security.py"]


def addon_files(name: str, version: str) -> dict[str, str]:
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,47}", name):
        raise ValueError("Use a technical addon name of 1–48 lowercase letters, digits and underscores")
    major = major_version(version)
    model = name + ".item"
    title = name.replace("_", " ").title()
    list_tag = "list" if major >= 18 else "tree"
    chatter = "<chatter/>" if major >= 18 else (
        '<div class="oe_chatter"><field name="message_follower_ids"/>'
        '<field name="activity_ids"/><field name="message_ids"/></div>'
    )
    constraint = ('_unique_reference = models.Constraint(\n'
                  '        "UNIQUE(company_id, reference)", "Reference must be unique per company.",\n    )'
                  if major >= 19 else
                  '_sql_constraints = [\n'
                  '        ("unique_reference", "unique(company_id, reference)", "Reference must be unique per company."),\n    ]')
    privilege = (f'''    <record id="privilege_items" model="res.groups.privilege">
        <field name="name">{title}</field>
        <field name="category_id" ref="module_category_items"/>
    </record>
''' if major >= 19 else "")
    group_category = ('<field name="privilege_id" ref="privilege_items"/>'
                      if major >= 19 else '<field name="category_id" ref="module_category_items"/>')
    files = {
        "__manifest__.py": f'''{{
    "name": "{title}",
    "author": "Odoo Dev (plantilla)",  # Sustituir por el autor del módulo.
    "version": "{major}.0.1.0.0",
    "license": "LGPL-3",
    "depends": ["base", "mail"],
    "data": {list(DATA_20 if major == 20 else DATA)!r},
    "installable": True,
}}
''',
        "__init__.py": "from . import models\n",
        "models/__init__.py": "from . import item\n",
        "models/item.py": f'''from odoo import _, api, fields, models
from odoo.exceptions import UserError


class Item(models.Model):
    _name = "{model}"
    _description = "{title} Item"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _check_company_auto = True

    name = fields.Char(required=True, tracking=True)
    reference = fields.Char(required=True, readonly=True, copy=False)
    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company, index=True,
    )
    partner_id = fields.Many2one("res.partner", check_company=True)

    {constraint}

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [dict(vals) for vals in vals_list]
        for vals in vals_list:
            if not vals.get("reference"):
                company_id = vals.get("company_id") or self.env.company.id
                sequence = self.env["ir.sequence"].with_company(company_id)
                vals["reference"] = sequence.next_by_code("{model}")
                if not vals["reference"]:
                    raise UserError(_("Configure a sequence for items."))
        return super().create(vals_list)
''',
        "security/groups.xml": f'''<odoo>
    <record id="module_category_items" model="ir.module.category">
        <field name="name">{title}</field>
    </record>
{privilege}    <record id="group_item_user" model="res.groups">
        <field name="name">Item user</field>
        {group_category}
    </record>
</odoo>
''',
        "security/ir.model.access.csv": (
            "id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\n"
            f"access_item_user,item user,model_{name}_item,group_item_user,1,1,1,0\n"
        ),
        "security/item_rules.xml": f'''<odoo>
    <record id="item_company_rule" model="ir.rule">
        <field name="name">Items in allowed companies</field>
        <field name="model_id" ref="model_{name}_item"/>
        <field name="domain_force">[('company_id', 'in', company_ids)]</field>
    </record>
</odoo>
''',
        "data/sequence.xml": f'''<odoo noupdate="1">
    <record id="sequence_item" model="ir.sequence">
        <field name="name">Item Reference</field>
        <field name="code">{model}</field>
        <field name="prefix">ITEM/</field>
        <field name="padding">5</field>
        <field name="company_id" eval="False"/>
    </record>
</odoo>
''',
        "views/item_views.xml": f'''<odoo>
    <record id="view_item_list" model="ir.ui.view">
        <field name="name">{model}.list</field>
        <field name="model">{model}</field>
        <field name="arch" type="xml">
            <{list_tag} default_order="id desc">
                <field name="reference"/>
                <field name="name"/>
                <field name="partner_id" optional="show"/>
                <field name="company_id" optional="show" groups="base.group_multi_company"/>
                <field name="create_date" optional="hide"/>
            </{list_tag}>
        </field>
    </record>
    <record id="view_item_form" model="ir.ui.view">
        <field name="name">{model}.form</field>
        <field name="model">{model}</field>
        <field name="arch" type="xml">
            <form>
                <sheet>
                    <div class="oe_title">
                        <label for="name"/>
                        <h1><field name="name" placeholder="Give this record a short name"/></h1>
                    </div>
                    <group>
                        <group string="Details">
                            <field name="partner_id"/>
                            <field name="company_id" groups="base.group_multi_company"/>
                            <field name="company_id" invisible="1" groups="!base.group_multi_company"/>
                        </group>
                        <group string="Tracking">
                            <field name="reference" readonly="1" required="0" placeholder="Assigned on save"/>
                            <field name="create_date" readonly="1"/>
                        </group>
                    </group>
                </sheet>
                {chatter}
            </form>
        </field>
    </record>
    <record id="view_item_search" model="ir.ui.view">
        <field name="name">{model}.search</field>
        <field name="model">{model}</field>
        <field name="arch" type="xml">
            <search>
                <field name="name" string="Name or reference"
                       filter_domain="['|', ('name', 'ilike', self), ('reference', 'ilike', self)]"/>
                <field name="partner_id"/>
                <field name="company_id" groups="base.group_multi_company"/>
                <filter name="mine" string="Created by me" domain="[('create_uid', '=', uid)]"/>
                <separator/>
                <filter name="created" string="Creation date" date="create_date"/>
                <group>
                    <filter name="by_partner" string="Contact" context="{{'group_by': 'partner_id'}}"/>
                    <filter name="by_company" string="Company" context="{{'group_by': 'company_id'}}"
                            groups="base.group_multi_company"/>
                </group>
            </search>
        </field>
    </record>
    <record id="action_item" model="ir.actions.act_window">
        <field name="name">{title}</field>
        <field name="res_model">{model}</field>
        <field name="view_mode">{list_tag},form</field>
        <field name="search_view_id" ref="view_item_search"/>
        <field name="help" type="html">
            <p class="o_view_nocontent_smiling_face">Create your first item</p>
            <p>Use items to track a reference and its company.</p>
        </field>
    </record>
    <menuitem id="menu_root" name="{title}" groups="group_item_user"/>
    <menuitem id="menu_items" name="Items" parent="menu_root" action="action_item" groups="group_item_user"/>
</odoo>
''',
        "tests/__init__.py": "from . import test_security\n",
        "tests/test_security.py": f'''from odoo.exceptions import AccessError
from odoo.tests import TransactionCase
from odoo.tests.common import new_test_user


class TestItemSecurity(TransactionCase):
    def test_create_and_company_isolation(self):
        company = self.env.company
        other = self.env["res.company"].sudo().create({{"name": "Other item company"}})
        user = new_test_user(
            self.env, login="{name}_reader", groups="base.group_user,{name}.group_item_user",
            company_id=company.id, company_ids=[(6, 0, company.ids)],
        )
        no_access = new_test_user(self.env, login="{name}_no_access", groups="base.group_user")
        model = self.env["{model}"]
        foreign_item = model.sudo().with_company(other).create({{"name": "Foreign item"}})
        own_model = model.with_user(user).with_context(allowed_company_ids=company.ids)
        item = own_model.create({{"name": "Own item"}})
        self.assertTrue(item.reference.startswith("ITEM/"))
        self.assertEqual(own_model.search([("id", "in", [item.id, foreign_item.id])]), item)
        with self.assertRaises(AccessError):
            item.with_user(no_access).read(["name"])
''',
    }

    if major == 20:
        del files["security/ir.model.access.csv"]
        del files["security/item_rules.xml"]
        files["security/ir.access.csv"] = (
            "id,name,model_id,group_id/id,operation,domain\n"
            f'access_item_user,Items in active companies,{model},group_item_user,cru,'
            '"[(\'company_id\', \'in\', company_ids)]"\n'
        )
    return {path: files[path] for path in addon_file_paths(version)}

def create_addon(path, version, *, dry_run=False):
    """Single write boundary for guided and direct scaffold commands."""
    from .access import require
    target = f"{major_version(version)}.0"
    files = addon_files(path.name, version)
    if path.exists() or path.is_symlink() or not path.parent.is_dir():
        raise ValueError("Elige una carpeta nueva dentro de un directorio existente.")
    if not dry_run:
        require("create")
        path.mkdir()
        for name, content in files.items():
            file = path / name
            file.parent.mkdir(parents=True, exist_ok=True)
            with file.open("x", encoding="utf-8") as out:
                out.write(content)
    return {"ok": True, "path": str(path), "series": target, "files": sorted(files)}
