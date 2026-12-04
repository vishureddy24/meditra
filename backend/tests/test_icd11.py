"""
Unit tests for WHO ICD-11 Terminology Service.
Uses mocked HTTP responses to avoid external API dependency during unit test runs.
"""

import unittest
from unittest.mock import patch, MagicMock
from app.services.icd11_service import search_icd11_disease, get_who_access_token


class TestICD11Service(unittest.TestCase):

    @patch("urllib.request.urlopen")
    def test_token_acquisition_success(self, mock_urlopen):
        # Mock OAuth token response
        mock_response = MagicMock()
        mock_response.read.return_value = b'{"access_token": "mock_token_123", "expires_in": 3600}'
        mock_response.__enter__.return_value = mock_response
        mock_urlopen.return_value = mock_response

        with patch("app.services.icd11_service.get_settings") as mock_settings:
            mock_settings.return_value.who_icd_client_id = "test_client_id"
            mock_settings.return_value.who_icd_client_secret = "test_secret"
            mock_settings.return_value.who_icd_token_url = "https://icdaccessmanagement.who.int/connect/token"

            token = get_who_access_token()
            self.assertIsNotNone(token)
            self.assertIn("mock_token", token)

    @patch("app.services.icd11_service.get_who_access_token", return_value="mock_bearer_token")
    @patch("urllib.request.urlopen")
    def test_search_icd11_matched(self, mock_urlopen, mock_token):
        # Mock WHO search result
        search_json = b'''{
            "destinationEntities": [
                {
                    "id": "http://id.who.int/icd/release/11/2026-01/mms/119724091",
                    "theCode": "5A11",
                    "title": "<em class=\'found\'>Type 2 diabetes mellitus</em>"
                }
            ]
        }'''
        mock_response = MagicMock()
        mock_response.read.return_value = search_json
        mock_response.__enter__.return_value = mock_response
        mock_urlopen.return_value = mock_response

        res = search_icd11_disease("type 2 diabetes mellitus")
        self.assertEqual(res["system"], "ICD-11")
        self.assertEqual(res["code"], "5A11")
        self.assertEqual(res["display"], "Type 2 diabetes mellitus")
        self.assertEqual(res["match_status"], "matched")

    @patch("app.services.icd11_service.get_who_access_token", return_value="mock_bearer_token")
    @patch("urllib.request.urlopen")
    def test_search_icd11_no_match(self, mock_urlopen, mock_token):
        search_json = b'{"destinationEntities": []}'
        mock_response = MagicMock()
        mock_response.read.return_value = search_json
        mock_response.__enter__.return_value = mock_response
        mock_urlopen.return_value = mock_response

        res = search_icd11_disease("nonexistent_disease_xyz_999")
        self.assertEqual(res["system"], "ICD-11")
        self.assertIsNone(res["code"])
        self.assertEqual(res["match_status"], "not_found")

    @patch("app.services.icd11_service.get_who_access_token", return_value=None)
    def test_search_icd11_missing_token_fallback(self, mock_token):
        res = search_icd11_disease("hypertension")
        self.assertEqual(res["system"], "ICD-11")
        self.assertIsNone(res["code"])
        self.assertEqual(res["match_status"], "error")


if __name__ == "__main__":
    unittest.main()
