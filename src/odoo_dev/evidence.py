"""Version-scoped example extraction. Source review is not runtime validation."""
import hashlib
import json
import re
from pathlib import Path

from .guidance import major_version

BLOCK = re.compile(r'(?:<!-- odoo-example: (\{[^\n]+\}) -->\s*)?```([^\n]*)\n(.*?)^```[ \t]*$', re.M | re.S)


def document_status(document: Path, skill: Path) -> dict:
    status = {"document": document.resolve().relative_to(skill.resolve()).as_posix(), "review": "unreviewed",
              "runtime_validation": "not-run", "sources": []}
    try:
        manifest = json.loads((skill / "review.json").read_text(encoding="utf-8"))
        entry = manifest["documents"][status["document"]]
        digest = hashlib.sha256(document.read_bytes()).hexdigest()
        if digest != entry["sha256"]:
            status["review"] = "stale-review"
        else:
            status.update(review=entry["level"], sources=entry.get("sources", []))
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return status


def documents(skill: Path) -> list[Path]:
    return [skill / "SKILL.md"] + [p for p in sorted((skill / "references").glob("*.md"))
        if p.resolve().is_relative_to(skill.resolve())]


def examples(skill: Path, version: str, concept: str = "") -> str:
    major = major_version(version)
    results = []
    for doc in documents(skill):
        status = document_status(doc, skill)
        if status["review"] != "source-reviewed":
            continue
        for match in BLOCK.finditer(doc.read_text(encoding="utf-8")):
            if not match[1]:
                continue
            try:
                meta = json.loads(match[1])
            except ValueError:
                continue
            if major not in meta.get("versions", []) or meta.get("level") != "source-reviewed":
                continue
            if concept and concept.casefold() not in match[3].casefold():
                continue
            results.append(f"### {status['document']} — Odoo {major}.0\n"
                f"Review: source-reviewed; runtime validation: not-run.\n"
                f"Requires: {meta.get('requires', 'Integrate and test in the target addon.')}\n"
                f"Sources: {', '.join(status['sources'])}\n"
                f"```{match[2]}\n{match[3]}```")
    return "\n\n".join(results) or "No reviewed examples for this version/concept. Unreviewed, stale or incompatible blocks are withheld."


def read_document(document: Path, skill: Path, version: str = "") -> str:
    status = document_status(document, skill)
    content = document.read_text(encoding="utf-8")
    if version:
        major = major_version(version)
        def filter_block(match):
            try:
                meta = json.loads(match[1] or '{}')
            except ValueError:
                meta = {}
            if (status['review'] == 'source-reviewed' and major in meta.get('versions', [])
                    and meta.get('level') == 'source-reviewed'):
                return match[0]
            return '> Code withheld: no current source review for the requested version.'
        content = BLOCK.sub(filter_block, content)
    return ("> Evidence: " + json.dumps(status, ensure_ascii=False) +
            "\n> Guidance is not production certification. Without a target version, this document may show mutually incompatible variants.\n\n" + content)
