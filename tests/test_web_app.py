import io
import unittest

import fitz
from fastapi.testclient import TestClient
from PIL import Image

from web_app import app


class PixelForgeWebApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def png_bytes(self, size=(160, 100), color="white"):
        buffer = io.BytesIO()
        Image.new("RGB", size, color).save(buffer, format="PNG")
        return buffer.getvalue()

    def test_home_head_probe_returns_success(self):
        response = self.client.head("/")
        self.assertEqual(response.status_code, 200)

    def test_health_reports_api_and_ocr(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
        self.assertIn("ocr", response.json())

    def test_open_image_returns_png_and_metadata(self):
        response = self.client.post(
            "/api/open",
            files={"file": ("sample.png", self.png_bytes(), "image/png")},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "image/png")
        self.assertEqual(response.headers["x-document-type"], "image")
        self.assertEqual(response.headers["x-page-count"], "1")
        self.assertEqual(Image.open(io.BytesIO(response.content)).size, (160, 100))

    def test_open_pdf_and_render_second_page(self):
        document = fitz.open()
        document.new_page(width=100, height=80)
        document.new_page(width=120, height=90)
        pdf = document.tobytes()
        document.close()
        opened = self.client.post(
            "/api/open", files={"file": ("source.pdf", pdf, "application/pdf")}
        )
        self.assertEqual(opened.status_code, 200)
        self.assertEqual(opened.headers["x-page-count"], "2")
        page = self.client.post(
            "/api/pdf/page",
            data={"page_index": "1"},
            files={"file": ("source.pdf", pdf, "application/pdf")},
        )
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.headers["x-page-index"], "1")

    def test_export_edited_image_as_single_page_pdf(self):
        png = self.png_bytes()
        response = self.client.post(
            "/api/export/pdf",
            data={"edited_pages": "{}"},
            files={"file": ("sample.png", png, "image/png")},
        )
        self.assertEqual(response.status_code, 200)
        with fitz.open(stream=response.content, filetype="pdf") as result:
            self.assertEqual(len(result), 1)

    def test_export_pdf_preserves_page_count(self):
        source = fitz.open()
        source.new_page(width=100, height=100)
        source.new_page(width=200, height=150)
        pdf = source.tobytes()
        source.close()
        edited = self.png_bytes((170, 170)).hex()
        response = self.client.post(
            "/api/export/pdf",
            data={"edited_pages": "{}"},
            files={"file": ("source.pdf", pdf, "application/pdf")},
        )
        self.assertEqual(response.status_code, 200)
        with fitz.open(stream=response.content, filetype="pdf") as result:
            self.assertEqual(len(result), 2)
            self.assertAlmostEqual(result[1].rect.width, 200)

    def test_auto_enhance_returns_same_dimensions(self):
        response = self.client.post(
            "/api/enhance",
            data={"mode": "auto", "strength": "60"},
            files={"file": ("sample.png", self.png_bytes(), "image/png")},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["x-enhancement-method"], "opencv-classical")
        self.assertEqual(Image.open(io.BytesIO(response.content)).size, (160, 100))

    def test_deblur_returns_image_with_original_dimensions(self):
        response = self.client.post(
            "/api/enhance",
            data={"mode": "deblur", "strength": "60"},
            files={"file": ("sample.png", self.png_bytes(), "image/png")},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["x-enhancement-mode"], "deblur")
        self.assertEqual(Image.open(io.BytesIO(response.content)).size, (160, 100))

    def test_upscale_doubles_dimensions(self):
        response = self.client.post(
            "/api/enhance",
            data={"mode": "upscale", "scale": "2"},
            files={"file": ("sample.png", self.png_bytes(), "image/png")},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Image.open(io.BytesIO(response.content)).size, (320, 200))

    def test_face_enhance_returns_image_and_face_count(self):
        response = self.client.post(
            "/api/enhance",
            data={"mode": "face", "strength": "60"},
            files={"file": ("sample.png", self.png_bytes(), "image/png")},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("x-face-count", response.headers)
        self.assertEqual(Image.open(io.BytesIO(response.content)).size, (160, 100))

    def test_old_photo_restore_returns_image(self):
        response = self.client.post(
            "/api/enhance",
            data={"mode": "oldphoto", "strength": "60"},
            files={"file": ("sample.png", self.png_bytes(), "image/png")},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["x-enhancement-mode"], "oldphoto")
        self.assertEqual(Image.open(io.BytesIO(response.content)).size, (160, 100))

    def test_scratch_repair_returns_image(self):
        response = self.client.post(
            "/api/enhance",
            data={"mode": "scratch", "strength": "60"},
            files={"file": ("sample.png", self.png_bytes(), "image/png")},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["x-enhancement-mode"], "scratch")
        self.assertIn("x-scratch-pixel-ratio", response.headers)
        self.assertEqual(Image.open(io.BytesIO(response.content)).size, (160, 100))

    def test_colorization_requires_pretrained_model(self):
        from unittest.mock import patch
        with patch("web_app._get_colorization_model", return_value=(None, None)):
            response = self.client.post(
                "/api/enhance",
                data={"mode": "colorize", "strength": "60"},
                files={"file": ("sample.png", self.png_bytes(), "image/png")},
            )
        self.assertEqual(response.status_code, 503)

    def test_upscale_rejects_output_over_pixel_limit(self):
        response = self.client.post(
            "/api/enhance",
            data={"mode": "upscale", "scale": "4"},
            files={"file": ("sample.png", self.png_bytes((3000, 2000)), "image/png")},
        )
        self.assertEqual(response.status_code, 413)

    def test_ocr_rejects_unsupported_language(self):
        response = self.client.post(
            "/api/ocr",
            data={"lang": "unsupported"},
            files={"file": ("sample.png", self.png_bytes(), "image/png")},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Supported OCR languages", response.json()["detail"])

    def test_reject_unsupported_file_extension(self):
        response = self.client.post(
            "/api/open",
            files={"file": ("malware.exe", b"not an image", "application/octet-stream")},
        )
        self.assertEqual(response.status_code, 415)


if __name__ == "__main__":
    unittest.main()
