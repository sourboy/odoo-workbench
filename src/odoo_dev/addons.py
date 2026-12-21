"""Offline addon discovery from inspected upstream manifests pinned to commits."""
import json
import re
from pathlib import Path

from .guidance import major_version, normalize


def find_addons(catalog_path: Path, task: str, odoo_version: str = '') -> dict:
    if not task.strip():
        raise ValueError('Describe the capability or name the technical addon to evaluate')
    series = f'{major_version(odoo_version)}.0' if odoo_version else None
    catalog = json.loads(catalog_path.read_text(encoding='utf-8'))
    query = normalize(task.strip())
    matches = []
    for item in catalog['addons']:
        terms = item['terms']
        if '_' in item['addon'] or query == item['addon']:
            terms = [item['addon'], *terms]
        matched = [term for term in terms if re.search(r'\b' + re.escape(term) + r'\b', query)]
        if matched:
            matches.append((max(map(len, matched)), item))
    matches.sort(key=lambda match: -match[0])

    candidates = []
    unresolved = []
    for _, item in matches:
        repo = f"https://github.com/{item['repository']}"
        match = item['series'].get(series)
        result = {'addon': item['addon'], 'repository': repo,
                  'purpose': item['purpose'], 'fit_check': item['fit_check']}
        if match is None:
            unresolved.append({**result, 'reason': 'series_unknown' if not series else 'no_manifest_evidence_for_series'})
            continue
        reason = None
        if match['installable'] is not True:
            reason = 'manifest_not_installable'
        elif item['repository'].startswith('OCA/') and not (match['version'] or '').startswith(series + '.'):
            reason = 'manifest_series_mismatch'
        reviewed = {**result, **match,
                    'manifest': f"{repo}/blob/{match['commit']}/{item['path']}/__manifest__.py"}
        if reason:
            unresolved.append({**reviewed, 'reason': reason})
        else:
            candidates.append({**reviewed, 'evidence': 'manifest-reviewed', 'integration_test': 'not-run'})

    return {
        'series': series, 'catalog_reviewed_on': catalog['reviewed_on'],
        'status': 'needs_target_series' if not series else 'candidates_to_evaluate' if candidates else 'no_curated_candidate',
        'candidates': candidates, 'unresolved_or_excluded': unresolved,
        'coverage': 'Curated snapshots. No live search. An empty result does not establish absence.',
        'search_sources': {
            'installed': 'Inspect installed addons, configuration and official Odoo features for the edition.',
            'oca': 'https://github.com/orgs/OCA/repositories',
            'community': 'https://apps.odoo.com/apps/modules',
        },
        'decision_steps': [
            'Search by business requirement in installed addons, Odoo, OCA and community sources before scaffolding.',
            'Check the current exact branch and commit, installable manifest, dependencies, license and issue/CI history.',
            'Compare functional coverage, permissions, data volume, operating cost and upgrade path on the target stack.',
            'Record reuse/configure, extend, or build, and the concrete unmet requirements. If lookup is blocked, mark it pending.',
        ],
    }
