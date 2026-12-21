"""Closed vocabulary. Notes can nominate a check, never supply its output or code."""
import ast
from dataclasses import dataclass
from pathlib import Path
import re

from defusedxml import ElementTree

from .inventory import read_source


@dataclass(frozen=True)
class Rule:
    signals: tuple[str, ...]
    fact: str
    control: str


RULES = {
    "attachment-size": Rule(
        (r"\bfile_size\b", r"int4|integer out of range|2\s*gib"),
        "ir.attachment.file_size usa Integer y la fuente define su columna como int4.",
        "Con metadatos sintéticos, acepta 2 147 483 647 y rechaza 2 147 483 648 antes de escribir el objeto. Comprueba la columna instalada."),
    "boolean-setting": Rule(
        (r"\bset_param\b", r"config_parameter", r"\bfalse\b"),
        "La rama de set_param para una clave existente elimina el parámetro al recibir False o None.",
        "Distingue clave ausente y falso explícito. Guarda falso, reabre ajustes y comprueba el lector con un valor predeterminado verdadero."),
    "unlink-compute": Rule(
        (r"\bunlink\b", r"set[ _]null"),
        "BaseModel.unlink llama a modified con before=True para sus campos.",
        "Compara vaciar el enlace con borrar el destino. Verifica las dependencias y relee tras finalizar la transacción. La llamada por sí sola no prueba la recomputación."),
    "employee-access": Rule(
        (r"\bhr\.version\b", r"\bhr\.employee\b", r"accesserror|permiso"),
        "hr.employee delega campos en hr.version mediante version_id.",
        "Aísla el campo delegado con el rol original y prueba una lectura permitida y otra denegada sin elevar privilegios."),
    "anonymous-route": Rule(
        (r"""\bauth\s*=\s*['"]?none\b""", r"request\.env"),
        "La autenticación none crea un entorno con identificador de usuario nulo en el flujo con base de datos.",
        "Prueba la ruta sin sesión, con sesión y sin base cuando proceda. Verifica las denegaciones previstas."),
    "session-load": Rule(
        (r"\bsession_info\b", r"consultas?|sql|latencia|agregad|count|rendimiento|carga"),
        "webclient_rendering_context invoca session_info al construir el contexto del cliente.",
        "Compara consultas, bytes y latencia de apertura con y sin los indicadores en una copia aislada."),
    "demo-fixtures": Rule(
        (r"--with-demo\b", r"prueba|datos|login|303|test"),
        "La opción --with-demo tiene my_default=False.",
        "Repite con una base desechable vacía y otra con datos de prueba explícitos. Verifica la base y el puerto efectivos."),
    "xml-comment": Rule(
        (r"xml", r"comentario|comment", r"--"),
        "El analizador XML rechaza dos guiones consecutivos dentro de un comentario.",
        "El control con un guion sí se analiza. Comprueba también la carga de la vista en la versión destino."),
}


def classify(body):
    candidates = [key for key, rule in RULES.items()
                  if all(re.search(term, body) for term in rule.signals)]
    return candidates[0] if len(candidates) == 1 else None


def _class(root: Path, suffix, name):
    paths = [root / "odoo" / suffix]
    if suffix.startswith("addons/"):
        paths.append(root / suffix)
    matches = [p for p in paths if p.is_file()]
    if len(matches) != 1 or matches[0].resolve() != matches[0]:
        raise ValueError("Unavailable or ambiguous source")
    tree = ast.parse(read_source(matches[0]))
    cls, = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name]
    return cls


def _method(cls, name):
    fn, = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == name]
    return fn


def _value(cls, name):
    value, = [n.value for n in cls.body if isinstance(n, ast.Assign)
              if any(isinstance(t, ast.Name) and t.id == name for t in n.targets)]
    return value


def _calls(fn, name):
    return (n for n in ast.walk(fn) if isinstance(n, ast.Call) and ast.unparse(n.func) == name)


def verify(key, root, major):
    """Only static facts and fixed synthetic controls. Never import the target addon."""
    base = "addons/base/models/"
    if key == "attachment-size":
        attachment = _class(root, base + "ir_attachment.py", "IrAttachment")
        size = _value(attachment, "file_size")
        number = _class(root, "orm/fields_numeric.py" if major >= 19 else "fields.py", "Integer")
        return (isinstance(size, ast.Call) and ast.unparse(size.func) == "fields.Integer"
                and ast.literal_eval(_value(number, "_column_type")) == ("int4", "int4"))
    if key == "employee-access":
        employee = _class(root, "addons/hr/models/hr_employee.py", "HrEmployee")
        return (ast.literal_eval(_value(employee, "_name")) == "hr.employee" and
                ast.literal_eval(_value(employee, "_inherits")).get("hr.version") == "version_id")
    if key == "unlink-compute":
        model = _class(root, "orm/models.py" if major >= 19 else "models.py", "BaseModel")
        return any(ast.unparse(c) == "self.modified(self._fields, before=True)"
                   for c in _calls(_method(model, "unlink"), "self.modified"))
    if key == "session-load":
        http = _class(root, "addons/web/models/ir_http.py", "IrHttp")
        return any(_calls(_method(http, "webclient_rendering_context"), "self.session_info"))
    if key == "anonymous-route":
        http = _class(root, base + "ir_http.py", "IrHttp")
        return any(len(c.args) > 1 and isinstance(c.args[1], ast.Constant) and c.args[1].value is None
                   for c in _calls(_method(http, "_auth_method_none"), "api.Environment"))
    if key == "demo-fixtures":
        options = _method(_class(root, "tools/config.py", "configmanager"), "_build_cli")
        return any(c.args and isinstance(c.args[0], ast.Constant) and c.args[0].value == "--with-demo"
                   and any(k.arg == "my_default" and isinstance(k.value, ast.Constant)
                           and k.value.value is False for k in c.keywords)
                   for c in _calls(options, "group.add_option"))
    if key == "boolean-setting":
        param = _class(root, base + "ir_config_parameter.py", "IrConfig_Parameter")
        return any(isinstance(n, ast.If) and ast.unparse(n.test) == "value is not False and value is not None"
                   and [ast.unparse(e) for e in n.orelse] == ["param.unlink()"]
                   for n in ast.walk(_method(param, "set_param")))
    if key == "xml-comment":
        ElementTree.fromstring("<odoo><!-- a-b --></odoo>")
        try:
            ElementTree.fromstring("<odoo><!-- a--b --></odoo>")
        except ElementTree.ParseError:
            return True
    return False
