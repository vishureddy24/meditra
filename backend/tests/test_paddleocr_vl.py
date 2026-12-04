"""
Unit tests for PaddleOCR-VL-1.6 Service.
Validates Windows environment flags, parsing logic for both markdown dict/str and fallback blocks,
layout-detection-based confidence extraction, uncalibrated flag, and transparent Tesseract fallback.
"""

import os
import unittest
from unittest.mock import patch, MagicMock
from PIL import Image as PILImage

from app.ocr.paddleocr_vl_service import (
    apply_windows_cpu_env,
    parse_paddleocr_vl_output,
    ocr_single_image,
)


class TestPaddleOCRVLService(unittest.TestCase):

    def test_windows_cpu_env(self):
        apply_windows_cpu_env()
        self.assertEqual(os.environ.get("FLAGS_use_mkldnn"), "0")
        self.assertEqual(os.environ.get("FLAGS_enable_pir_api"), "0")
        self.assertEqual(os.environ.get("PADDLE_DISABLE_MKLDNN"), "1")

    def test_parse_markdown_dict(self):
        mock_res = MagicMock()
        mock_res.markdown = {
            "markdown_texts": "## Patient Information\nName: John Doe",
            "markdown_images": {}
        }
        mock_res.get.return_value = {
            "boxes": [
                {"score": 0.95},
                {"score": 0.85}
            ]
        }
        text, conf, calibrated = parse_paddleocr_vl_output(mock_res)
        self.assertIn("John Doe", text)
        self.assertAlmostEqual(conf, 0.90, places=2)
        self.assertTrue(calibrated)

    def test_parse_markdown_str(self):
        mock_res = MagicMock()
        mock_res.markdown = "## Diagnosis\nEssential Hypertension"
        mock_res.get.return_value = {
            "boxes": [{"score": 0.92}]
        }
        text, conf, calibrated = parse_paddleocr_vl_output(mock_res)
        self.assertEqual(text, "## Diagnosis\nEssential Hypertension")
        self.assertAlmostEqual(conf, 0.92, places=2)
        self.assertTrue(calibrated)

    def test_parse_unmeasured_heuristic(self):
        # When text exists but no boxes were detected
        mock_res = MagicMock()
        mock_res.markdown = "## Undetected Box Snippet"
        mock_res.get.return_value = {"boxes": []}
        text, conf, calibrated = parse_paddleocr_vl_output(mock_res)
        self.assertEqual(text, "## Undetected Box Snippet")
        self.assertEqual(conf, 0.50)
        self.assertFalse(calibrated)

    def test_parse_parsing_res_fallback(self):
        mock_res = MagicMock()
        mock_res.markdown = ""
        mock_block1 = MagicMock()
        mock_block1.block_content = "Examination Header"
        mock_block2 = MagicMock()
        mock_block2.block_content = "Vitals table content"

        def mock_get(key, default=None):
            if key == "parsing_res_list":
                return [mock_block1, mock_block2]
            if key == "layout_det_res":
                return {"boxes": [{"score": 0.88}]}
            return default

        mock_res.get.side_effect = mock_get

        text, conf, calibrated = parse_paddleocr_vl_output(mock_res)
        self.assertIn("Examination Header", text)
        self.assertIn("Vitals table content", text)
        self.assertAlmostEqual(conf, 0.88, places=2)
        self.assertTrue(calibrated)

    def test_parse_empty_result(self):
        mock_res = MagicMock()
        mock_res.markdown = ""
        mock_res.get.return_value = {}
        text, conf, calibrated = parse_paddleocr_vl_output(mock_res)
        self.assertEqual(text, "")
        self.assertEqual(conf, 0.0)
        self.assertTrue(calibrated)

    @patch("app.ocr.paddleocr_vl_service.run_paddleocr_vl_inference")
    def test_ocr_single_image_paddleocr_success(self, mock_infer):
        mock_infer.return_value = ("Medical Report Text", 0.94, True)
        img = PILImage.new("RGB", (100, 100), color="white")

        res = ocr_single_image(img, prefer_paddleocr_vl=True)
        self.assertEqual(res["text"], "Medical Report Text")
        self.assertEqual(res["confidence"], 0.94)
        self.assertTrue(res["confidence_calibrated"])
        self.assertEqual(res["engine_used"], "paddleocr-vl-1.6")
        self.assertFalse(res["fallback_triggered"])
        self.assertIsNone(res["fallback_reason"])

    @patch("app.ocr.paddleocr_vl_service.run_tesseract_ocr")
    @patch("app.ocr.paddleocr_vl_service.run_paddleocr_vl_inference")
    def test_ocr_single_image_fallback_on_exception(self, mock_infer, mock_tess):
        mock_infer.side_effect = RuntimeError("VLM worker out of memory")
        mock_tess.return_value = ("Tesseract Extracted Text", 0.82)
        img = PILImage.new("RGB", (100, 100), color="white")

        res = ocr_single_image(img, prefer_paddleocr_vl=True)
        self.assertEqual(res["text"], "Tesseract Extracted Text")
        self.assertEqual(res["confidence"], 0.82)
        self.assertTrue(res["confidence_calibrated"])
        self.assertEqual(res["engine_used"], "tesseract_fallback")
        self.assertTrue(res["fallback_triggered"])
        self.assertIn("out of memory", res["fallback_reason"])

    @patch("app.ocr.paddleocr_vl_service.run_tesseract_ocr")
    def test_ocr_single_image_prefer_tesseract(self, mock_tess):
        mock_tess.return_value = ("Tesseract Only Result", 0.89)
        img = PILImage.new("RGB", (100, 100), color="white")

        res = ocr_single_image(img, prefer_paddleocr_vl=False)
        self.assertEqual(res["text"], "Tesseract Only Result")
        self.assertEqual(res["confidence"], 0.89)
        self.assertEqual(res["engine_used"], "tesseract")
        self.assertFalse(res["fallback_triggered"])


if __name__ == "__main__":
    unittest.main()
