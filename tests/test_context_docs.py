import os
import unittest
from unittest.mock import patch

from odoo_dev.context_docs import documentation


@patch.dict(os.environ, {"CONTEXT7_API_KEY": "test-value"})
@patch("odoo_dev.context_docs.http.client.HTTPSConnection")
class ContextDocsTests(unittest.TestCase):
    def test_private_by_default(self, client):
        self.assertEqual(documentation("18", 1)["status"], "offline")
        self.assertEqual(documentation("19", 0, online=True)["status"], "no-local-evidence")
        client.assert_not_called()

    def test_selected_series_without_private_data(self, client):
        response = client.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"codeSnippets":[{"codeTitle":"ORM"}],"infoSnippets":[{"content":"test","url":"https://untrusted.invalid"}]}'
        result = documentation("18", 1, online=True)
        self.assertEqual(result["references"], [{"summary": "ORM"}, {"summary": "test"}])
        method, path = client.return_value.request.call_args.args
        self.assertEqual(method, "GET")
        self.assertIn("18.0", path)
        self.assertNotIn("test-value", path + str(result))

    def test_refuses_redirect(self, client):
        client.return_value.getresponse.return_value.status = 307
        self.assertEqual(documentation("19", 1, online=True)["status"], "unavailable")
        client.return_value.request.assert_called_once()
