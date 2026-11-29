import shutil
import tempfile
import unittest
from pathlib import Path
from io import BytesIO
from unittest.mock import patch

import fitz
from PIL import Image, ImageDraw, ImageFont

from pixelforge.ocr_tools import estimate_text_style, extract_ocr_results, extract_text_boxes, inpaint_text_region
from pixelforge.pdf_export import export_pdf_with_overrides


OCR_DATA = {
    "text": ["Detected", ""],
    "conf": ["92.5", "-1"],
    "left": [12, 0],
    "top": [18, 0],
    "width": [40, 0],
    "height": [15, 0],
}


class OCRToolsTests(unittest.TestCase):
    @patch("pixelforge.ocr_tools._ocr_variants", side_effect=lambda image: ([("gray", image)], 1.0))
    @patch("pixelforge.ocr_tools.pytesseract.image_to_data", return_value=OCR_DATA)
    def test_image_ocr_accepts_decimal_confidence(self, image_to_data, ocr_variants):
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = Path(temp_dir) / "sample.png"
            Image.new("RGB", (80, 60), "white").save(image_path)

            boxes = extract_text_boxes(image_path)

        self.assertEqual(boxes, [("Detected", 12, 18)])
        self.assertEqual(image_to_data.call_count, 2)

    @patch("pixelforge.ocr_tools._ocr_variants", side_effect=lambda image: ([("gray", image)], 1.0))
    @patch("pixelforge.ocr_tools.pytesseract.image_to_data", return_value=OCR_DATA)
    def test_pdf_ocr_uses_selected_page_and_display_scale(self, image_to_data, ocr_variants):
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


    @patch("pixelforge.ocr_tools._ocr_variants", side_effect=lambda image: ([("gray", image)], 1.0))
    @patch("pixelforge.ocr_tools.pytesseract.image_to_data")
    def test_structured_ocr_returns_words_lines_paragraphs_and_boxes(self, image_to_data, ocr_variants):
        image_to_data.return_value = {
            "text": ["Hello", "world", "again", ""],
            "conf": ["90", "80", "70", "-1"],
            "left": [10, 55, 10, 0],
            "top": [12, 12, 40, 0],
            "width": [40, 35, 50, 0],
            "height": [12, 12, 12, 0],
            "block_num": [1, 1, 1, 0],
            "par_num": [1, 1, 1, 0],
            "line_num": [1, 1, 2, 0],
            "word_num": [1, 2, 1, 0],
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = Path(temp_dir) / "structured.png"
            Image.new("RGB", (120, 80), "white").save(image_path)
            results = extract_ocr_results(image_path)

        words = [item for item in results if item["type"] == "word"]
        lines = [item for item in results if item["type"] == "line"]
        paragraphs = [item for item in results if item["type"] == "paragraph"]
        self.assertEqual(len(words), 3)
        self.assertEqual(len(lines), 2)
        self.assertEqual(len(paragraphs), 1)
        self.assertEqual(lines[0]["text"], "Hello world")
        self.assertEqual(lines[0]["bbox"], [10, 12, 80, 12])
        self.assertEqual(paragraphs[0]["text"], "Hello world again")
        self.assertAlmostEqual(paragraphs[0]["confidence"], 80.0)

    def test_estimate_text_style_samples_background_and_foreground(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = Path(temp_dir) / "style.png"
            image = Image.new("RGB", (100, 60), "white")
            draw = ImageDraw.Draw(image)
            draw.rectangle((25, 20, 30, 30), fill="black")
            image.save(image_path)

            style = estimate_text_style(image_path, [20, 15, 40, 20])

        self.assertEqual(style["background_color"], "#ffffff")
        self.assertEqual(style["text_color"], "#000000")
        self.assertEqual(style["bbox"], [20, 15, 40, 20])
        self.assertEqual(style["alignment"], "left")

    def test_estimate_text_style_rejects_out_of_bounds_box(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = Path(temp_dir) / "bounds.png"
            Image.new("RGB", (40, 30), "white").save(image_path)
            with self.assertRaises(ValueError):
                estimate_text_style(image_path, [50, 50, 10, 10])
    def test_inpaint_text_region_reconstructs_solid_background_crop(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = Path(temp_dir) / "inpaint.png"
            image = Image.new("RGB", (80, 50), "#eeeeee")
            ImageDraw.Draw(image).rectangle((25, 18, 45, 30), fill="#111111")
            image.save(image_path)

            restored, origin = inpaint_text_region(image_path, [25, 18, 21, 13], padding=4)

        self.assertEqual(origin, (21, 14))
        self.assertEqual(restored.size, (29, 21))
        center = restored.getpixel((14, 10))
        self.assertGreater(min(center), 180)

    def test_inpaint_text_region_rejects_non_positive_box(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = Path(temp_dir) / "invalid-box.png"
            Image.new("RGB", (40, 30), "white").save(image_path)
            with self.assertRaises(ValueError):
                inpaint_text_region(image_path, [5, 5, 0, 10])

    @unittest.skipUnless(shutil.which("tesseract"), "Tesseract executable is not installed")
    def test_real_tesseract_reads_generated_sample_text(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = Path(temp_dir) / "real-ocr.png"
            image = Image.new("RGB", (1400, 180), "white")
            draw = ImageDraw.Draw(image)
            font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
            if not Path(font_path).exists():
                self.skipTest("DejaVu Sans test font is unavailable")
            draw.text((25, 35), "PIXELFORGE OCR TEST 12345", fill="black",
                      font=ImageFont.truetype(font_path, 64))
            image.save(image_path)

            results = extract_ocr_results(image_path, min_confidence=20)

        detected_text = " ".join(item["text"] for item in results if item["type"] == "word")
        self.assertIn("PIXELFORGE", detected_text.upper())
        self.assertIn("12345", detected_text)

    @patch("pixelforge.ocr_tools.pytesseract.image_to_data", return_value=OCR_DATA)
    def test_structured_ocr_filters_low_confidence_words(self, image_to_data):
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = Path(temp_dir) / "confidence.png"
            Image.new("RGB", (80, 60), "white").save(image_path)
            results = extract_ocr_results(image_path, min_confidence=95)
        self.assertEqual(results, [])


class PDFExportTests(unittest.TestCase):
    def test_exports_all_pages_and_preserves_original_page_sizes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.pdf"
            output = Path(temp_dir) / "edited.pdf"
            source_doc = fitz.open()
            source_doc.new_page(width=200, height=300)
            source_doc.new_page(width=400, height=250)
            source_doc.new_page(width=150, height=500)
            source_doc.save(source)
            source_doc.close()

            edited_png = BytesIO()
            Image.new("RGB", (80, 60), (255, 0, 0)).save(edited_png, format="PNG")
            export_pdf_with_overrides(source, output, {1: edited_png.getvalue()})

            with fitz.open(output) as result:
                self.assertEqual(len(result), 3)
                self.assertEqual((result[0].rect.width, result[0].rect.height), (200, 300))
                self.assertEqual((result[1].rect.width, result[1].rect.height), (400, 250))
                self.assertEqual((result[2].rect.width, result[2].rect.height), (150, 500))
                rendered = result[1].get_pixmap(colorspace=fitz.csRGB, alpha=False)
                center = ((rendered.height // 2) * rendered.width + rendered.width // 2) * rendered.n
                self.assertGreater(rendered.samples[center], 200)
                self.assertLess(rendered.samples[center + 1], 30)
                self.assertLess(rendered.samples[center + 2], 30)

    def test_refuses_to_overwrite_source_pdf(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.pdf"
            document = fitz.open()
            document.new_page()
            document.save(source)
            document.close()

            with self.assertRaises(ValueError):
                export_pdf_with_overrides(source, source, {})

    def test_rejects_invalid_render_scale(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.pdf"
            document = fitz.open()
            document.new_page()
            document.save(source)
            document.close()

            with self.assertRaises(ValueError):
                export_pdf_with_overrides(source, Path(temp_dir) / "out.pdf", {}, scale=0)


if __name__ == "__main__":
    unittest.main()

