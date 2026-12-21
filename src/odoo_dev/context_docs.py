"""Attach optional public documentation to local evidence. Never export a project query."""
import http.client
import json
import os
from urllib.parse import urlencode

from .sources import series


def documentation(version, checked, online=False):
    target = series(version)
    result = {"series": target, "status": "offline", "references": [],
              "note": "Orientación externa sin verificar. La fuente local de la serie decide la compatibilidad."}
    if not online:
        return result
    if not checked:
        return dict(result, status="no-local-evidence")
    key = os.environ.get("CONTEXT7_API_KEY")
    if not key:
        return dict(result, status="unavailable")
    # A fixed public library and topic. No symbols, paths, chat text or source are passed.
    params = urlencode({"libraryId": "/odoo/documentation", "type": "json",
                        "query": f"Odoo {target} ORM models fields permissions view inheritance and testing"})
    conn = http.client.HTTPSConnection("context7.com", timeout=6)
    try:
        conn.request("GET", "/api/v2/context?" + params, headers={"Authorization": "Bearer " + key})
        response = conn.getresponse()
        if response.status != 200:  # Do not redirect the authorization header.
            return dict(result, status="unavailable")
        raw = response.read(262145)
        if len(raw) > 262144:
            return dict(result, status="too-large")
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            return dict(result, status="invalid")
        for group in ("codeSnippets", "infoSnippets"):
            rows = payload.get(group, [])
            if not isinstance(rows, list):
                continue
            for row in rows:
                if not isinstance(row, dict):
                    continue
                title = row.get("codeTitle") or row.get("content")
                if isinstance(title, str) and title.strip():
                    ref = {"summary": " ".join(title.split())[:350]}
                    url = row.get("codeId") or row.get("pageId") or row.get("url")
                    if isinstance(url, str) and url.startswith(("https://github.com/odoo/documentation/",
                                                              "https://www.odoo.com/documentation/")):
                        ref["url"] = url[:550]
                    result["references"].append(ref)
                    if len(result["references"]) >= 6:
                        return dict(result, status="informational")
        return dict(result, status="informational" if result["references"] else "empty")
    except (OSError, ValueError, http.client.HTTPException, RecursionError):
        return dict(result, status="unavailable")
    finally:
        conn.close()
