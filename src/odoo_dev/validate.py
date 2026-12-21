"""Offline catalog integrity checks. Does not certify Odoo examples."""
import json
import hashlib
import re
from pathlib import Path


def validate_catalog() -> dict:
    from .api import _all_skills, _parse_frontmatter, _INTENT_MAP
    skills = dict(_all_skills())
    errors = []
    reviewed_documents = 0
    unreviewed_documents = 0
    for name, folder in skills.items():
        entry = folder / 'SKILL.md'
        meta = _parse_frontmatter(entry.read_text(encoding='utf-8'))
        for key in ('name', 'description'):
            if not meta.get(key):
                errors.append(f'{name}: missing {key}')
        review_path = folder / 'review.json'
        try:
            reviews = json.loads(review_path.read_text(encoding="utf-8")).get('documents', {}) if review_path.exists() else {}
        except (OSError, ValueError):
            errors.append(f'{name}: malformed review.json')
            reviews = {}
        documents = [entry] + sorted((folder / 'references').glob('*.md'))
        for doc in documents:
            if not doc.resolve().is_relative_to(folder.resolve()):
                errors.append(f'{name}: reference outside skill: {doc.name}')
                continue
            review = reviews.get(doc.relative_to(folder).as_posix())
            if review:
                reviewed_documents += 1
                if review.get('sha256') != hashlib.sha256(doc.read_bytes()).hexdigest():
                    errors.append(f'{name}/{doc.name}: stale review; inspect changes before renewing hash')
                if review.get('level') == 'source-reviewed' and not review.get('sources'):
                    errors.append(f'{name}/{doc.name}: source review without sources')
                if review.get('level') not in {'source-reviewed', 'guidance-reviewed', 'project-specific-unverified'}:
                    errors.append(f'{name}/{doc.name}: unknown review level')
            else:
                unreviewed_documents += 1
            for target in re.findall(r'\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
                if '://' in target or target.startswith('#'):
                    continue
                target = target.split('#', 1)[0]
                if target and not (doc.parent / target).exists():
                    errors.append(f'{name}/{doc.name}: broken link {target}')
    for _, paths in _INTENT_MAP:
        for path in paths:
            if path not in skills:
                errors.append(f'intent map: missing skill {path}')
    return {'skills': len(skills), 'reviewed_documents': reviewed_documents,
            'unreviewed_documents': unreviewed_documents, 'errors': sorted(set(errors)),
            'scope': 'Catalog structure, routing and review integrity only; run Odoo tests in each target series separately'}


def main():
    result = validate_catalog()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    raise SystemExit(bool(result['errors']))


if __name__ == '__main__':
    main()
