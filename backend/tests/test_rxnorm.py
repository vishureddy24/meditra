"""
Unit tests for NLM RxNorm Terminology Service.
Uses mocked HTTP responses.
"""

import unittest
from unittest.mock import patch, MagicMock
from app.services.rxnorm_service import search_rxnorm_medicine


class TestRxNormService(unittest.TestCase):

    @patch("urllib.request.urlopen")
    def test_search_rxnorm_exact_match(self, mock_urlopen):
        # Mock rxcui.json response
        rxcui_json = b'{"idGroup": {"rxnormId": ["1191"]}}'
        prop_json = b'{"properties": {"rxcui": "1191", "name": "aspirin"}}'

        resp1 = MagicMock()
        resp1.read.return_value = rxcui_json
        resp1.__enter__.return_value = resp1

        resp2 = MagicMock()
        resp2.read.return_value = prop_json
        resp2.__enter__.return_value = resp2

        mock_urlopen.side_effect = [resp1, resp2]

        res = search_rxnorm_medicine("aspirin")
        self.assertEqual(res["system"], "RxNorm")
        self.assertEqual(res["code"], "1191")
        self.assertEqual(res["display"], "aspirin")
        self.assertEqual(res["match_status"], "matched")

    @patch("urllib.request.urlopen")
    def test_search_rxnorm_approximate_match(self, mock_urlopen):
        # Mock rxcui.json empty response + approximateTerm candidate response
        rxcui_json = b'{"idGroup": {}}'
        approx_json = b'{"approximateGroup": {"candidate": [{"rxcui": "370611", "name": "aspirin Oral Tablet"}]}}'

        resp1 = MagicMock()
        resp1.read.return_value = rxcui_json
        resp1.__enter__.return_value = resp1

        resp2 = MagicMock()
        resp2.read.return_value = approx_json
        resp2.__enter__.return_value = resp2

        mock_urlopen.side_effect = [resp1, resp2]

        res = search_rxnorm_medicine("aspirin tablet")
        self.assertEqual(res["system"], "RxNorm")
        self.assertEqual(res["code"], "370611")
        self.assertEqual(res["display"], "aspirin Oral Tablet")
        self.assertEqual(res["match_status"], "matched")

    @patch("urllib.request.urlopen")
    def test_search_rxnorm_no_match(self, mock_urlopen):
        rxcui_json = b'{"idGroup": {}}'
        approx_json = b'{"approximateGroup": {"candidate": []}}'

        resp1 = MagicMock()
        resp1.read.return_value = rxcui_json
        resp1.__enter__.return_value = resp1

        resp2 = MagicMock()
        resp2.read.return_value = approx_json
        resp2.__enter__.return_value = resp2

        mock_urlopen.side_effect = [resp1, resp2]

        res = search_rxnorm_medicine("nonexistent_medicine_123")
        self.assertEqual(res["system"], "RxNorm")
        self.assertIsNone(res["code"])
        self.assertEqual(res["match_status"], "not_found")


if __name__ == "__main__":
    unittest.main()
