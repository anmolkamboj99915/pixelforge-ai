import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import fitz
from PIL import Image

from pixelforge.ocr_tools import extract_text_boxes


OCR_DATA = {
    "text": ["Detected", ""],
    "conf": ["92.5", "-1"],
    "left": [12, 0],
    "top": [18, 0],
}


class OCRToolsTests(unittest.TestCase):
    @patch("pixelforge.ocr_tools.pytesseract.image_to_data", return_value=OCR_DATA)
    def test_image_ocr_accepts_decimal_confidence(self, image_to_data):
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = Path(temp_dir) / "sample.png"
            Image.new("RGB", (80, 60), "white").save(image_path)

            boxes = extract_text_boxes(image_path)

        self.assertEqual(boxes, [("Detected", 12, 18)])
        image_to_data.assert_called_once()

    @patch("pixelforge.ocr_tools.pytesseract.image_to_data", return_value=OCR_DATA)
    def test_pdf_ocr_uses_selected_page_and_display_scale(self, image_to_data):
        with tempfile.TemporaryDirectory() as temp_dir:
            pdf_path = Path(temp_dir) / "two-pages.pdf"
            document = fitz.open()
            document.new_page(width=100, height=100)
            document.new_page(width=200, height=150)
            document.save(pdf_path)
            document.close()

            boxes = extract_text_boxes(pdf_path, page_index=1)

        self.assertEqual(boxes, [("Detected", 12, 18)])
        image = image_to_data.call_args.args[0]
        self.assertEqual(image.size, (340, 255))

    def test_pdf_page_index_out_of_range_raises(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            pdf_path = Path(temp_dir) / "one-page.pdf"
            document = fitz.open()
            document.new_page(width=100, height=100)
            document.save(pdf_path)
            document.close()

            with self.assertRaises(IndexError):
                extract_text_boxes(pdf_path, page_index=1)


if __name__ == "__main__":
    unittest.main()
