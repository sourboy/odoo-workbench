"""Installation prompts for humans. Automation receives structured information instead."""
import json
from pathlib import Path
import sys

from .console import ask
from .risk import assess_risk, risk_summary
from .native import verification_summary, verify
from .sources import list_sources, series
from .workflows import STEPS, workflow


def choose_sources(version=""):
    state = list_sources()
    print("Fuentes de Odoo disponibles")
    for key, location in state["sources"].items():
        print(f"  {key} · {location}")
    for issue in state["problems"]:
        print(issue)
    if state["missing"]:
        print("Sin registrar · " + ", ".join(state["missing"]))
    if version:
        print("Serie de instalación · " + series(version))
    print("Enter conserva las disponibles. Escribe ayuda para ver cómo descargar las que falten.")
    path = ask("Carpeta local con una o varias versiones de Odoo [Enter para continuar] › ")
    if path.lower() == "ayuda":
        print("\n".join(state["instructions"]))
        path = ask("Carpeta local [Enter para continuar] › ")
    if path:
        preview = list_sources(path)
        for key, location in preview["sources"].items():
            print(f"  {key} · {location}")
        if ask("¿Registrar estas rutas para tus asistentes locales? [s/N] ").lower() in ("s", "si", "sí"):
            state = list_sources(path, register=True)
    return state


def choose_workflow(task="", config=None):
    plan = workflow(task, config=config)
    print("Flujos disponibles")
    choices = list(plan["options"])
    for i, name in enumerate(choices, 1):
        tag = " (recomendado)" if name == plan["recommended"] else ""
        print(f"  {i}. {plan['options'][name]} · {name}{tag}")
    print(plan["reason"])
    choice = ask(f"Elige número o nombre [Enter para {plan['workflow']}] › ")
    if choice:
        if choice.isdecimal() and 1 <= int(choice) <= len(choices):
            choice = choices[int(choice) - 1]
        plan = workflow(task, choice)
    print(" → ".join(plan["steps"]))
    if ask("¿Personalizar los pasos? [s/N] ").lower() in ("s", "si", "sí"):
        for key, title in STEPS.items():
            print(f"  {key} · {title}")
        plan = workflow(task, plan["workflow"], ask("Pasos elegidos separados por comas › "))
    print(plan["policy"])
    return plan


def save_workflow(path, plan):
    with Path(path).open("x", encoding="utf-8") as file:
        json.dump({k: plan[k] for k in ("workflow", "steps")}, file, indent=2)
        file.write("\n")


def setup(interactive=True):
    if not interactive or not sys.stdin.isatty():
        return {"sources": list_sources(), "workflow": workflow(), "next": "odoo-dev setup",
                "workspace": "odoo-dev workspace"}
    sources = choose_sources()
    plan = choose_workflow(ask("¿Qué vas a desarrollar? [Enter para módulo nuevo] › "))
    path = ask("Guardar preferencias en un archivo nuevo [Enter para omitir] › ")
    if path:
        save_workflow(Path(path).expanduser(), plan)
    if ask("¿Organizar las carpetas de un proyecto local nuevo? [s/N] ").lower() in ("s", "si", "sí"):
        from .workspace_cli import wizard
        print(wizard(sources))
    else:
        print("Cuando quieras crear el entorno, ejecuta odoo-dev workspace.")
    return f"Fuentes registradas · {len(sources['sources'])}. Flujo elegido · {plan['workflow']}."


def prepare_lab(path, version, *, config=None):
    print("Odoo Dev · Antes de instalar en el laboratorio")
    state = choose_sources(version)
    if series(version) not in state["sources"]:
        print("Falta la fuente de esta serie. El laboratorio no certifica las API nativas.")
    else:
        print(verification_summary(verify(version, project=path)))
    risk = assess_risk(path, version)
    print(risk_summary(risk))
    task = ("recomputar" if "recompute" in risk["steps"] else
            "alto volumen bigdata" if "volume" in risk["steps"] else "")
    if risk["report_candidates"]:
        task += " reporte"
    plan = choose_workflow(task, config=config)
    if plan["workflow"] == "migration":
        print("Una actualización de la misma serie no prueba una migración. Se requieren los dos árboles.")
    if ask("¿Instalar y ejecutar pruebas en Docker temporal con este código de confianza? [s/N] ").lower() not in (
            "s", "si", "sí"):
        raise ValueError("Instalación cancelada antes de iniciar Docker.")
    return plan
