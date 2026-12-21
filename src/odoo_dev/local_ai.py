"""Optional local-only Ollama bridge grounded in deterministic Odoo Dev evidence.

Never bundles model weights, never contacts remote servers, never reads project
secrets, and never approves releases or claims runtime validation.
"""
from __future__ import annotations

import http.client
import json
import os
import re
from urllib.parse import urlparse

from . import api
from .guidance import major_version

DEFAULT_HOST = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen2.5-coder:3b"
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,119}$")
MAX_RESPONSE_BYTES = 262_144
MAX_CONTEXT_CHARS = 3_600

SYSTEM_PROMPT = (
    "Eres un asistente técnico de Odoo que responde en español de forma concisa y verificable. "
    "Usa EXCLUSIVAMENTE la evidencia proporcionada por Odoo Dev para la serie indicada. "
    "Reglas estrictas:\n"
    "1. Prioriza reutilización nativa/OCA, configuración y extensiones declarativas antes de sobrescribir métodos.\n"
    "2. Nunca inventes modelos, campos, métodos ORM ni compatibilidad fuera de la evidencia recibida.\n"
    "3. Si falta evidencia o serie confirmada, dilo explícitamente e indica el comando de verificación "
    "(por ejemplo: odoo-dev verify, odoo-dev validate-addon, odoo-dev security --strict o odoo-dev preflight).\n"
    "4. Nunca declares el código probado en ejecución ni aprobado para producción.\n"
)


def parse_local_host(raw: str = "") -> tuple[str, int, str]:
    """Allow only explicit local loopback HTTP endpoints (prevents SSRF and data exfiltration)."""
    value = (raw or os.environ.get("OLLAMA_HOST", "") or DEFAULT_HOST).strip()
    if "://" not in value:
        value = "http://" + value
    parsed = urlparse(value)
    if parsed.scheme != "http":
        raise ValueError("Solo se admite http:// local para Ollama (por ejemplo http://127.0.0.1:11434).")
    if parsed.username or parsed.password:
        raise ValueError("No incluyas credenciales en la URL de Ollama.")
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise ValueError("Usa solo el host y puerto de Ollama, sin rutas ni parámetros.")
    host = (parsed.hostname or "").lower()
    if host not in LOOPBACK_HOSTS:
        raise ValueError("Por privacidad, odoo-dev ask solo se conecta a Ollama en loopback (127.0.0.1, localhost o ::1).")
    try:
        port = parsed.port or 11434
    except ValueError as exc:
        raise ValueError("Puerto de Ollama inválido.") from exc
    if not 1 <= port <= 65535:
        raise ValueError("Puerto de Ollama fuera de rango (1–65535).")
    display_host = f"[{host}]" if ":" in host else host
    return host, port, f"http://{display_host}:{port}"


def _grounded_evidence(question: str, version: str = "") -> tuple[dict, str]:
    series = f"{major_version(version)}.0" if version else ""
    blueprint = json.loads(api.get_development_blueprint(question, series))
    if "error" in blueprint:
        raise ValueError(blueprint["error"])
    skills = [row["path"] for row in blueprint.get("task_skills", []) if isinstance(row, dict) and row.get("path")][:2]
    reuse = [row["addon"] for row in blueprint.get("reuse_review", {}).get("candidates", [])
             if isinstance(row, dict) and row.get("addon")]
    challenge = blueprint.get("challenge", {})
    case_checks = blueprint.get("case_checks", [])
    workload = blueprint.get("workload", {})

    sections = [
        f"Serie objetivo: {series or 'SIN CONFIRMAR (pedir confirmación antes de escribir código)'}",
        f"Enfoque recomendado: {workload.get('approach', '')}",
    ]
    if blueprint.get("version"):
        v = blueprint["version"]
        rules = {k: v[k] for k in ("xml_modifiers", "list_view_root", "chatter", "kanban_template",
                                   "constraints", "group_category", "domain_api", "controller_type") if k in v}
        sections.append("Reglas verificadas de la serie: " + json.dumps(rules, ensure_ascii=False))
    if reuse:
        sections.append("Addons nativos/OCA a evaluar primero: " + ", ".join(reuse))
    if challenge:
        sections.append(
            "Contraste antes de programar: "
            f"Pregunta={challenge.get('question', '')} | "
            f"Alternativa={challenge.get('alternative', '')} | "
            f"Contraejemplo={challenge.get('counterexample', '')}"
        )
    if case_checks:
        checks = "; ".join(f"{c.get('id')}: {c.get('probe', '')}" for c in case_checks[:3])
        sections.append("Casos relacionados: " + checks)

    remaining = MAX_CONTEXT_CHARS - sum(len(s) for s in sections)
    for skill_path in skills:
        if remaining <= 200:
            break
        doc = api.read_skill(skill_path, series)
        body = doc.partition("\n\n")[2] if doc.startswith("> Evidence:") else doc
        excerpt = body.strip()[: max(200, min(1400, remaining))]
        sections.append(f"--- Skill {skill_path} ---\n{excerpt}")
        remaining -= len(excerpt)

    evidence = {
        "series": series or None,
        "skills": skills,
        "reuse": reuse,
        "approach": workload.get("approach", ""),
        "challenge": challenge,
        "case_checks": case_checks,
    }
    return evidence, "\n\n".join(sections)[:MAX_CONTEXT_CHARS]


def ask_ollama(
    question: str,
    *,
    version: str = "",
    model: str = "",
    host: str = "",
    timeout: int = 45,
    dry_run: bool = False,
) -> dict:
    prompt = (question or "").strip()
    if not prompt:
        raise ValueError("Indica una pregunta concreta sobre Odoo.")
    if len(prompt) > 2000:
        raise ValueError("La pregunta es demasiado larga (máximo 2000 caracteres).")
    if type(timeout) is not int or not 5 <= timeout <= 180:
        raise ValueError("El tiempo límite (--timeout) debe ser un entero entre 5 y 180 segundos.")

    selected_model = (model or os.environ.get("ODOO_DEV_OLLAMA_MODEL", "") or DEFAULT_MODEL).strip()
    if not MODEL_RE.fullmatch(selected_model):
        raise ValueError("Nombre de modelo Ollama inválido (ejemplo: qwen2.5-coder:3b).")

    hostname, port, endpoint = parse_local_host(host)
    evidence, context_text = _grounded_evidence(prompt, version)

    base = {
        "model": selected_model,
        "host": endpoint,
        "local_only": True,
        "advisory_only": True,
        "runtime_validation": "not-run",
        "context_chars": len(context_text),
        **evidence,
        "note": "Sugerencia orientativa de modelo local con evidencia de Odoo Dev. Verificar con odoo-dev verify y pruebas reales.",
    }
    if dry_run:
        return {**base, "ok": True, "status": "preview", "dry_run": True}

    body = json.dumps({
        "model": selected_model,
        "stream": False,
        "options": {"temperature": 0.1},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Evidencia de Odoo Dev:\n{context_text}\n\nPregunta del desarrollador:\n{prompt}"},
        ],
    }).encode("utf-8")

    conn = http.client.HTTPConnection(hostname, port, timeout=timeout)
    try:
        conn.request("POST", "/api/chat", body=body, headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            return {**base, "ok": False, "status": "too_large",
                    "error": "Respuesta de Ollama demasiado grande."}
        if response.status == 404:
            return {**base, "ok": False, "status": "model_not_found",
                    "error": f"El modelo '{selected_model}' no está disponible en Ollama. Descárgalo con: ollama pull {selected_model}"}
        if response.status != 200:
            return {**base, "ok": False, "status": "ollama_error",
                    "error": f"Ollama respondió con estado HTTP {response.status}."}
        payload = json.loads(raw.decode("utf-8"))
        message = payload.get("message") if isinstance(payload, dict) else None
        answer = message.get("content", "").strip() if isinstance(message, dict) else ""
        if not answer:
            return {**base, "ok": False, "status": "empty_response",
                    "error": "Ollama devolvió una respuesta vacía."}
        return {**base, "ok": True, "status": "answered", "answer": answer}
    except (OSError, http.client.HTTPException):
        return {
            **base,
            "ok": False,
            "status": "ollama_unavailable",
            "error": (f"No se pudo conectar con Ollama en {endpoint}. "
                      f"Inicia Ollama (`ollama serve`) y descarga el modelo (`ollama pull {selected_model}`), "
                      "o consulta las skills devueltas sin modelo local."),
        }
    except (ValueError, UnicodeDecodeError):
        return {**base, "ok": False, "status": "invalid_response",
                "error": "No se pudo interpretar la respuesta JSON de Ollama."}
    finally:
        conn.close()
