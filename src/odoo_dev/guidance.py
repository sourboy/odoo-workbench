"""Conservative, versioned decisions shared by MCP tools and tests."""
import re
import unicodedata

SUPPORTED = tuple(range(15, 21))


def normalize(text: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFKD', text.lower())
                   if not unicodedata.combining(c))


def major_version(value: str) -> int:
    match = re.fullmatch(r'(\d+)(?:\.0)?', str(value).strip())
    if not match:
        raise ValueError('Use an explicit Odoo series, e.g. 18.0')
    major = int(match[1])
    if major not in SUPPORTED:
        raise ValueError('Catalog covers Odoo 15–20.0; other versions require source verification')
    return major


def version_profile(value: str) -> dict:
    major = major_version(value)
    profile = {
        'version': f'{major}.0', 'major': major,
        'xml_modifiers': 'direct expressions' if major >= 17 else 'attrs / states',
        'list_view_root': 'list' if major >= 18 else 'tree',
        'cron_numbercall_doall': 'removed' if major >= 18 else 'available',
        'controller_type': 'jsonrpc' if major >= 19 else 'json',
        'constraints': 'models.Constraint' if major >= 19 else '_sql_constraints',
        'aggregation_attribute': 'aggregator' if major >= 18 else 'group_operator',
        'precompute': 'available' if major >= 16 else 'unavailable',
        'access_check': 'check_access' if major >= 18 else 'check_access_rights + check_access_rule',
        'hooks': 'env' if major >= 17 else 'pre_init: cr; post_init/uninstall: cr, registry',
        'owl': 'Owl 3 (verify bundled revision)' if major == 20 else 'OWL 1' if major == 15 else 'OWL 2 (verify bundled minor)',
        'read_group_public': ('tuple API; relational groups return IDs and aggregated relations return ID lists' if major == 20
                              else 'dictionary API; deprecated in favor of _read_group / formatted_read_group' if major == 19
                              else 'dictionary API (available)'),
        'name_get': 'removed; customize _compute_display_name' if major >= 18 else 'deprecated; customize _compute_display_name' if major == 17 else 'available',
        'savepointcase': 'removed; use TransactionCase' if major >= 17 else 'deprecated; use TransactionCase',
        'form_import': 'from odoo.tests import Form',
        'chatter': '<chatter/>' if major >= 18 else 'oe_chatter with mail fields',
        'kanban_template': 'card' if major >= 18 else 'kanban-box',
        'group_category': 'res.groups.privilege + privilege_id' if major >= 19 else 'res.groups.category_id',
        'security_data': 'ir.access records with operation and domain' if major == 20 else 'ir.model.access grants and ir.rule domains',
        'company_dependent_storage': 'JSONB' if major >= 18 else 'ir.property',
        'domain_api': 'odoo.fields.Domain; do not import odoo.osv' if major == 20 else 'odoo.fields.Domain; odoo.osv deprecated' if major == 19 else 'domain lists and odoo.osv.expression',
        'read_group_api': '_read_group tuple API' if major >= 17 else 'read_group dictionary API',
        'applicable_rules': [
            'Inspect the target source and installed OCA branch before using API signatures',
            'Extend fields, views and dedicated models before overriding methods',
            'Preserve ORM security and business actions for operational writes',
        ],
        'sources': [
            f'https://www.odoo.com/documentation/{major}.0/developer/reference/user_interface/view_architectures.html',
            f'https://github.com/odoo/odoo/blob/{major}.0/odoo/addons/base/models/ir_cron.py',
            f'https://github.com/odoo/odoo/blob/{major}.0/odoo/' + ('orm/models.py' if major >= 19 else 'models.py'),
            f'https://github.com/odoo/odoo/blob/{major}.0/odoo/' + ('http/routing_map.py' if major == 20 else 'http.py'),
            f'https://github.com/odoo/odoo/blob/{major}.0/odoo/' + ('orm/fields.py' if major >= 19 else 'fields.py'),
            f'https://github.com/odoo/odoo/blob/{major}.0/odoo/modules/loading.py',
            f'https://github.com/odoo/odoo/blob/{major}.0/addons/web/static/lib/owl/owl.js',
        ],
        'scope': 'Source-reviewed API transitions only; not runtime certification; snapshot hashes in skills/sources.json',
    }
    if major == 20:
        profile['sources'].append('https://github.com/odoo/odoo/blob/20.0/odoo/addons/base/models/ir_access.py')
        profile['runtime_requirements'] = {'python_minimum': '3.12', 'postgresql_minimum': 16}
    return profile


def compatibility(feature: str, versions: list[str]) -> dict:
    key = normalize(feature.strip())
    aliases = {
        'ir.access': 'security_data', 'ir.model.access': 'security_data', 'ir.rule': 'security_data',
        'read_group': 'read_group_public', 'name_get': 'name_get', '_compute_display_name': 'name_get',
        'display_name': 'name_get', 'savepointcase': 'savepointcase',
        'form': 'form_import', 'form import': 'form_import', 'chatter': 'chatter', 'oe_chatter': 'chatter',
        'kanban': 'kanban_template', 'kanban-box': 'kanban_template', 'card': 'kanban_template',
        'res.groups': 'group_category', 'res.groups.privilege': 'group_category',
        'category_id': 'group_category', 'privilege_id': 'group_category',
        'company_dependent': 'company_dependent_storage', 'ir.property': 'company_dependent_storage',
        'domain': 'domain_api', 'odoo.fields.domain': 'domain_api',
        'odoo.osv': 'domain_api', 'odoo.osv.expression': 'domain_api',
        'json': 'controller_type', 'jsonrpc': 'controller_type',
        'constraints': 'constraints', '_sql_constraints': 'constraints', 'models.constraint': 'constraints',
        'aggregator': 'aggregation_attribute', 'group_operator': 'aggregation_attribute',
        'precompute': 'precompute', 'check_access': 'access_check',
        'hooks': 'hooks', 'owl': 'owl', '_read_group': 'read_group_api',
        'attrs': 'xml_modifiers', 'states': 'xml_modifiers',
        'xml': 'xml_modifiers', 'tree': 'list_view_root', 'list': 'list_view_root',
        'numbercall': 'cron_numbercall_doall', 'doall': 'cron_numbercall_doall',
    }
    profiles = [version_profile(v) for v in versions]
    field = aliases.get(key)
    paths = {
        'form_import': 'odoo/tests/__init__.py', 'savepointcase': 'odoo/tests/common.py',
        'domain_api': 'odoo/orm/domains.py', 'group_category': 'odoo/addons/base/models/res_groups.py',
    }
    sources = list(dict.fromkeys(s for p in profiles for s in p['sources'])) if field else []
    for p in profiles:
        path = paths.get(field)
        if field == 'domain_api' and p['major'] < 19:
            path = 'odoo/osv/expression.py'
        if field == 'group_category' and p['major'] < 19:
            path = 'odoo/addons/base/models/res_users.py'
        if field == 'security_data':
            path = 'odoo/addons/base/models/ir_access.py' if p['major'] == 20 else 'odoo/addons/base/models/ir_model.py'
        if path:
            sources.append(f"https://github.com/odoo/odoo/blob/{p['version']}/{path}")
    return {
        'feature': feature, 'status': 'documented' if field else 'needs_source_verification',
        'versions': {p['version']: p[field] if field else 'Unknown: inspect target source'
                     for p in profiles},
        'sources': sources,
    }


def workload_decision(record_count: int, operation: str, batch_size: int = 1000) -> dict:
    operation = normalize(operation.strip())
    aliases = {'escribir': 'write', 'leer': 'read', 'reporte': 'report',
               'informe': 'report', 'importar': 'import', 'buscar': 'search',
               'agregar': 'aggregate', 'exportar': 'export', 'lote': 'batch'}
    operation = aliases.get(operation, operation)
    if record_count < 0 or batch_size <= 0:
        raise ValueError('record_count must be >= 0 (0 = unknown); batch_size must be > 0')
    if operation not in {'write', 'read', 'search', 'aggregate', 'batch', 'report', 'import', 'export'}:
        raise ValueError('operation must be write/read/search/aggregate/batch/report/import/export')
    writes = operation in {'write', 'batch', 'import'}
    analytics = operation in {'aggregate', 'report'}
    approach = ('ORM business actions in bounded batches' if writes else
                'ORM aggregation first; dedicated reporting model if needed' if analytics else
                'Selective ORM reads with bounded fields and keyset pagination')
    return {
        'record_count': record_count or None, 'operation': operation,
        'approach': approach, 'batch_size_starting_point': batch_size,
        'recommended_tools': (['create(vals_list)', 'recordset.write()', 'existing business actions',
                               'ir.cron or OCA queue_job when runtime requires it'] if writes else
                              ['read_group (verify target API)', 'pivot/graph', 'SQL view only with security design']
                              if analytics else ['search/read with domain, fields, limit and stable order']),
        'reasoning': 'Table size alone does not determine cost; measure rows touched, selectivity, joins and write amplification.',
        'measure': ['rows touched per operation', 'p95 latency', 'SQL query count',
                    'peak memory', 'locks and concurrent writes', 'data freshness requirement'],
        'anti_patterns_to_avoid': ['SQL writes replacing business workflows', 'unbounded recordsets',
                                   'manual commits in ordinary model or job methods',
                                   'disabling prefetch or stored computes without measurements'],
        'escalation': ['Profile representative data and user permissions',
                       'Reduce round trips and evaluate selective indexes',
                       'Use resumable jobs for long work, with idempotency and bounded retries',
                       'For repeated expensive analytics, evaluate snapshots or external warehouse with explicit freshness'],
        'security': 'Raw SQL bypasses ACLs and record rules; company filtering alone is not equivalent to authorization.',
    }
