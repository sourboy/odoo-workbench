"""Record an explicit human/agent source review; never infer runtime validation."""
import argparse
import hashlib
import json
from pathlib import Path


def record_review(skill: Path, document: str, level: str, sources: list[str], note: str) -> None:
    skill = skill.resolve()
    target = (skill / document).resolve()
    if not (skill / 'SKILL.md').is_file() or not target.is_relative_to(skill) or target.suffix != '.md':
        raise ValueError('Use an existing skill and a Markdown document inside it')
    if level not in {'source-reviewed', 'guidance-reviewed', 'project-specific-unverified'}:
        raise ValueError('Unsupported review level')
    if not note.strip() or (level == 'source-reviewed' and not sources):
        raise ValueError('Review note required; source-reviewed also requires primary source URLs')
    if any(not url.startswith('https://') for url in sources):
        raise ValueError('Sources must be explicit HTTPS URLs')
    path = skill / 'review.json'
    manifest = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {'documents': {}}
    manifest['runtime_validation'] = 'not-run'
    manifest['documents'][target.relative_to(skill).as_posix()] = {
        'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
        'level': level, 'sources': sources, 'note': note,
    }
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('skill', type=Path)
    parser.add_argument('document')
    parser.add_argument('--level', required=True)
    parser.add_argument('--source', action='append', default=[])
    parser.add_argument('--note', required=True)
    args = parser.parse_args()
    try:
        record_review(args.skill, args.document, args.level, args.source, args.note)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
