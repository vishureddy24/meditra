"""
Unit tests for LOINC Terminology Service.
Uses mocked HTTP responses.
"""

import unittest
from urllib.error import HTTPError
from unittest.mock import patch, MagicMock
from app.services.loinc_service import search_loinc_lab_test


class TestLOINCService(unittest.TestCase):

    @patch("app.services.loinc_service.get_settings")
    @patch("urllib.request.urlopen")
    def test_search_loinc_matched(self, mock_urlopen, mock_settings):
        mock_settings.return_value.loinc_username = "test_user"
        mock_settings.return_value.loinc_password = "test_password"
        mock_settings.return_value.loinc_search_url = "https://loinc.regenstrief.org/searchapi/loincs"

        loinc_json = b'''{
            "results": [
                {
                    "loincNumber": "2345-7",
                    "displayName": "Glucose [Mass/volume] in Blood"
                }
            ]
        }'''

        mock_response = MagicMock()
        mock_response.read.return_value = loinc_json
        mock_response.__enter__.return_value = mock_response
        mock_urlopen.return_value = mock_response

        res = search_loinc_lab_test("uncommon_lab_auth_test")
        self.assertEqual(res["system"], "LOINC")
        self.assertEqual(res["code"], "2345-7")
        self.assertIn("Glucose", res["display"])
        self.assertEqual(res["match_status"], "matched")

    @patch("app.services.loinc_service.get_settings")
    @patch("urllib.request.urlopen")
    def test_search_loinc_no_match(self, mock_urlopen, mock_settings):
        mock_settings.return_value.loinc_username = "test_user"
        mock_settings.return_value.loinc_password = "test_password"
        mock_settings.return_value.loinc_search_url = "https://loinc.regenstrief.org/searchapi/loincs"

        loinc_json = b'{"results": []}'

        mock_response = MagicMock()
        mock_response.read.return_value = loinc_json
        mock_response.__enter__.return_value = mock_response
        mock_urlopen.return_value = mock_response

        res = search_loinc_lab_test("unknown_lab_xyz")
        self.assertEqual(res["system"], "LOINC")
        self.assertIsNone(res["code"])
        self.assertEqual(res["match_status"], "not_found")

    @patch("app.services.loinc_service.get_settings")
    @patch("urllib.request.urlopen")
    def test_search_loinc_auth_failure_401(self, mock_urlopen, mock_settings):
        mock_settings.return_value.loinc_username = "test_user"
        mock_settings.return_value.loinc_password = "test_password"
        mock_settings.return_value.loinc_search_url = "https://loinc.regenstrief.org/searchapi/loincs"

        mock_urlopen.side_effect = HTTPError("url", 401, "Unauthorized", {}, None)

        res = search_loinc_lab_test("uncommon_lab_auth_test")
        self.assertEqual(res["system"], "LOINC")
        self.assertIsNone(res["code"])
        self.assertEqual(res["match_status"], "error")


if __name__ == "__main__":
    unittest.main()
