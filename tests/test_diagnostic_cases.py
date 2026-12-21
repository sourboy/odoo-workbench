"""Synthetic symptoms only. These tests exercise routing, not an Odoo instance."""
import json
import unittest

from odoo_dev import api, cli
from odoo_dev.case_checks import case_checks


class DiagnosticCases(unittest.TestCase):
    def test_symptoms_have_retrievable_guides_in_both_flows(self):
        for major, examples in (
            (18, (
                ("reconcile-latency", "La conciliación sigue lenta después del índice"),
                ("batch-finish", "Dos workers terminan en paralelo pero el lote queda pendiente"),
                ("ch-cut", "El balance de ClickHouse no cuadra con PostgreSQL"),
            )),
            (19, (
                ("optional-pdf", "Un error de PDF revierte la operación principal"),
                ("asset-units", "Error de libsass en min(100%, 10rem)"),
                ("employee-access", "AccessError en hr.version solo desde web"),
                ("menu-query", "Dos menús activos en la misma ruta con distintos parámetros"),
                ("xml-comment", "XMLSyntaxError: double hyphen within comment"),
                ("anonymous-route", "Falla request.env.user con auth='none'"),
                ("field-language", "El campo desaparece al cambiar de idioma"),
                ("demo-fixtures", "No carga datos demo en mi base de pruebas"),
                ("session-load", "session_info lento por consultas agregadas"),
                ("unlink-compute", "El computado queda desactualizado después de unlink"),
                ("boolean-setting", "Un booleano config_parameter vuelve a True al reabrir ajustes"),
                ("attachment-size", "integer out of range en ir.attachment.file_size"),
                ("staging-storage", "El staging neutralizado sigue escribiendo en el bucket"),
            )),
            (None, (
                ("export-ack", "HTTP 200 con registros rechazados en la exportación"),
                ("export-progress", "La exportación por lotes supera el 100%"),
            )),
        ):
            for key, symptom in examples:
                with self.subTest(key=key):
                    version = str(major or 19)
                    debug = json.loads(api.get_debugging_plan(symptom, version))
                    plan = json.loads(api.get_development_blueprint(symptom, version))
                    self.assertEqual(plan["case_checks"], debug["case_checks"])
                    self.assertEqual([c["id"] for c in debug["case_checks"]], [key])
                    case, = debug["case_checks"]
                    self.assertEqual(case["origin_series"], f"{major}.0" if major else None)
                    self.assertEqual(case["different_series"], major is None)
                    guide = api.read_skill_reference(case["skill"], case["reference"], version)
                    self.assertIn(key, guide)
                    self.assertEqual(debug["status"], "triage_required")

    def test_cli_keeps_origin_and_probe_when_target_changes(self):
        for command in ("debug", "plan"):
            args = cli.parser().parse_args([command, "Computado obsoleto al borrar con set null",
                                            "-v", "18", "--json"])
            output = cli.execute(args)
            case, = (json.loads(output) if isinstance(output, str) else output)["case_checks"]
            self.assertEqual(case["origin_series"], "19.0")
            self.assertTrue(case["different_series"])
            self.assertIn("@api.depends", case["probe"])

    def test_no_diagnosis_from_isolated_words_or_inferred_redirect(self):
        for text in ("Añadir un menú", "Generar PDF de factura", "Cambiar el booleano",
                     "Modificar la vista de empleados", "Conciliar pagos", "Crear un adjunto",
                     "El importe supera el 100% del presupuesto",
                     "fetch con opaqueredirect y status 0", "Validar XML", "Probar ruta auth='public'"):
            with self.subTest(text=text):
                self.assertEqual(case_checks(text, {"major": 19}), [])

    def test_mixed_signals_stay_bounded_and_versioned(self):
        text = "Conciliación lenta, session_info lento, AccessError en hr.version y error XML en comentario"
        cases = case_checks(text, {"major": 19})
        self.assertEqual(len(cases), 3)
        self.assertEqual({(c["origin_series"], c["different_series"]) for c in cases},
                         {("18.0", True), ("19.0", False)})
