import io
import json
import unittest

import cv2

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

    def test_ai_edit_requires_provider_configuration(self):
        from unittest.mock import patch
        with patch.dict("os.environ", {"AI_API_KEY": ""}):
            response = self.client.post("/api/ai/edit", json={"message": "Make the heading blue", "layers": [], "history": []})
        self.assertEqual(response.status_code, 503)
        self.assertIn("AI_API_KEY", response.json()["detail"])

    def test_open_image_returns_png_and_metadata(self):
        response = self.client.post(
            "/api/open",
            files={"file": ("sample.png", self.png_bytes(), "image/png")},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "image/png")
        self.assertEqual(response.headers["x-document-type"], "image")
        self.assertEqual(response.headers["x-page-count"], "1")
        self.assertEqual(Image.open(io.BytesIO(response.content)).size, (320, 200))
        self.assertEqual(response.headers["x-original-width"], "160")
        self.assertEqual(response.headers["x-working-width"], "320")
        self.assertIn("document-denoise-contrast-sharpen", response.headers["x-document-enhancement"])



    def test_perspective_detect_endpoint_returns_source_coordinates(self):
        import numpy as np
        source=np.full((600,760,3),55,dtype=np.uint8)
        corners=np.array([[145,65],[660,105],[610,535],[95,490]],dtype=np.int32)
        cv2.fillConvexPoly(source,corners,(248,248,245))
        buffer=io.BytesIO()
        Image.fromarray(source).save(buffer,format="PNG")
        response=self.client.post("/api/perspective/detect",
            files={"file":("page.png",buffer.getvalue(),"image/png")})
        self.assertEqual(response.status_code,200)
        payload=response.json()
        self.assertTrue(payload["detected"])
        self.assertEqual(payload["width"],760)
        self.assertEqual(payload["height"],600)
        self.assertEqual(len(payload["corners"]),4)
        self.assertGreaterEqual(payload["confidence"],0.62)

    def test_perspective_detect_endpoint_provides_manual_fallback_corners(self):
        response=self.client.post("/api/perspective/detect",
            files={"file":("plain.png",self.png_bytes((320,240),"#777777"),"image/png")})
        self.assertEqual(response.status_code,200)
        payload=response.json()
        self.assertFalse(payload["detected"])
        self.assertEqual(len(payload["corners"]),4)
        self.assertEqual(payload["confidence"],0.0)

    def test_perspective_apply_uses_manual_corners_and_rejects_invalid_geometry(self):
        import numpy as np
        source=np.full((600,760,3),55,dtype=np.uint8)
        original_corners=np.array([[145,65],[660,105],[610,535],[95,490]],dtype=np.int32)
        cv2.fillConvexPoly(source,original_corners,(248,248,245))
        buffer=io.BytesIO()
        Image.fromarray(source).save(buffer,format="PNG")
        manual=[[150,70],[655,110],[605,530],[100,485]]
        response=self.client.post("/api/perspective/apply",
            files={"file":("page.png",buffer.getvalue(),"image/png")},
            data={"corners":json.dumps(manual)})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.headers["x-perspective-correction"],"true")
        self.assertEqual(response.headers["x-perspective-confidence"],"manual")
        corrected=Image.open(io.BytesIO(response.content))
        self.assertGreater(corrected.width,400)
        self.assertGreater(corrected.height,300)
        invalid=self.client.post("/api/perspective/apply",
            files={"file":("page.png",buffer.getvalue(),"image/png")},
            data={"corners":json.dumps([[10,10],[10,10],[10,10],[10,10]])})
        self.assertEqual(invalid.status_code,422)

    def test_perspective_correction_rectifies_clear_document_quadrilateral(self):
        import numpy as np
        from web_app import _detect_document_quadrilateral, _perspective_correct_document
        source=np.full((600,760,3),55,dtype=np.uint8)
        corners=np.array([[145,65],[660,105],[610,535],[95,490]],dtype=np.int32)
        cv2.fillConvexPoly(source,corners,(248,248,245))
        for y in range(150,460,55):
            cv2.line(source,(155,y),(590,y+25),(35,35,35),3)
        original=Image.fromarray(source)
        detected,confidence=_detect_document_quadrilateral(original)
        self.assertIsNotNone(detected)
        self.assertGreaterEqual(confidence,0.62)
        corrected,applied=_perspective_correct_document(original)
        self.assertGreaterEqual(applied,0.62)
        self.assertGreater(corrected.width,400)
        self.assertGreater(corrected.height,300)
        self.assertLess(abs(corrected.width/corrected.height-1.25),0.25)

    def test_perspective_correction_rejects_ambiguous_plain_photo(self):
        from web_app import _perspective_correct_document
        image=Image.new("RGB",(320,240),(125,110,95))
        corrected,confidence=_perspective_correct_document(image)
        self.assertEqual(confidence,0.0)
        self.assertIs(corrected,image)

    def test_open_raster_reports_perspective_correction_metadata(self):
        import numpy as np
        source=np.full((600,760,3),55,dtype=np.uint8)
        corners=np.array([[145,65],[660,105],[610,535],[95,490]],dtype=np.int32)
        cv2.fillConvexPoly(source,corners,(248,248,245))
        for y in range(150,460,55):
            cv2.line(source,(155,y),(590,y+25),(35,35,35),3)
        buffer=io.BytesIO()
        Image.fromarray(source).save(buffer,format="PNG")
        response=self.client.post("/api/open",files={"file":("perspective-scan.png",buffer.getvalue(),"image/png")})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.headers["x-perspective-correction"],"true")
        self.assertGreaterEqual(float(response.headers["x-perspective-confidence"]),0.62)
        self.assertIn("perspective-",response.headers["x-document-enhancement"])

    def test_document_deskew_corrects_consistent_small_rotation(self):
        from web_app import _deskew_document_image, _estimate_document_skew_angle
        import numpy as np
        width,height=600,800
        source=np.full((height,width,3),255,dtype=np.uint8)
        for y in range(100,700,65):
            cv2.line(source,(70,y),(530,y),(20,20,20),2)
        matrix=cv2.getRotationMatrix2D((width/2,height/2),-3.0,1.0)
        rotated=cv2.warpAffine(source,matrix,(width,height),borderValue=(255,255,255))
        rotated_image=Image.fromarray(rotated)
        estimated=_estimate_document_skew_angle(rotated_image)
        self.assertGreater(estimated,2.0)
        self.assertLess(estimated,4.0)
        corrected,applied=_deskew_document_image(rotated_image)
        self.assertAlmostEqual(applied,estimated,places=3)
        self.assertGreaterEqual(corrected.width,width)
        self.assertGreaterEqual(corrected.height,height)

    def test_document_deskew_leaves_unstructured_photo_orientation_unchanged(self):
        from web_app import _deskew_document_image
        image=Image.new("RGB",(240,180),(125,110,95))
        corrected,angle=_deskew_document_image(image)
        self.assertEqual(angle,0.0)
        self.assertEqual(corrected.size,image.size)

    def test_open_image_reports_automatic_deskew_metadata(self):
        import numpy as np
        width,height=600,800
        source=np.full((height,width,3),255,dtype=np.uint8)
        for y in range(100,700,65):
            cv2.line(source,(70,y),(530,y),(20,20,20),2)
        matrix=cv2.getRotationMatrix2D((width/2,height/2),-3.0,1.0)
        rotated=cv2.warpAffine(source,matrix,(width,height),borderValue=(255,255,255))
        buffer=io.BytesIO();Image.fromarray(rotated).save(buffer,format="PNG")
        response=self.client.post("/api/open",files={"file":("tilted-scan.png",buffer.getvalue(),"image/png")})
        self.assertEqual(response.status_code,200)
        self.assertGreater(float(response.headers["x-deskew-angle"]),2.0)
        self.assertIn("deskew-",response.headers["x-document-enhancement"])


    def test_open_image_can_return_unmodified_source_for_comparison(self):
        response=self.client.post("/api/open",data={"enhance":"false"},files={"file":("source.png",self.png_bytes(),"image/png")})
        self.assertEqual(response.status_code,200)
        self.assertEqual(Image.open(io.BytesIO(response.content)).size,(160,100))
        self.assertEqual(response.headers["x-document-enhancement"],"none-source-image")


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

    def test_ocr_uses_multiple_preprocessing_and_language_passes(self):
        from unittest.mock import patch
        from PIL import ImageDraw
        import tempfile
        from pathlib import Path
        image = Image.new("RGB", (180, 70), "white")
        ImageDraw.Draw(image).text((8, 18), "Test 123", fill="black")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ocr.png"
            image.save(path)
            calls = []
            def fake_ocr(img, lang, config, output_type):
                calls.append((lang, config))
                return {"text": ["Test"], "conf": ["90"], "left": [8], "top": [18],
                        "width": [40], "height": [15], "block_num": [1],
                        "par_num": [1], "line_num": [1], "word_num": [1]}
            with patch("pixelforge.ocr_tools.pytesseract.image_to_data", side_effect=fake_ocr):
                from pixelforge.ocr_tools import extract_ocr_results
                results = extract_ocr_results(path, min_confidence=20, lang="eng+hin")
        self.assertGreaterEqual(len(calls), 8)
        self.assertEqual(sum(item["type"] == "word" for item in results), 1)
        self.assertEqual(sum(item["type"] == "line" for item in results), 1)
        self.assertEqual(sum(item["type"] == "paragraph" for item in results), 1)

    def test_devanagari_script_detection_uses_unicode_range(self):
        from pixelforge.ocr_tools import _script_kind
        self.assertEqual(_script_kind("किसी"), "hin")
        self.assertEqual(_script_kind("Lava"), "eng")
        self.assertEqual(_script_kind("AI मॉडल"), "mixed")

    def test_ocr_tiles_overlap_for_large_newspaper_images(self):
        from PIL import Image
        from pixelforge.ocr_tools import _ocr_tiles
        image = Image.new("RGB", (1080, 698), "white")
        tiles = _ocr_tiles(image)
        self.assertEqual(len(tiles), 4)
        for tile, x, y in tiles:
            self.assertGreater(tile.width, 0)
            self.assertGreater(tile.height, 0)
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)
            self.assertLessEqual(x + tile.width, image.width)
            self.assertLessEqual(y + tile.height, image.height)

    def test_ocr_prefers_script_matching_language_pass(self):
        from pixelforge.ocr_tools import _candidate_score
        hindi = {"text": "किसी", "confidence": 72, "language": "hin"}
        wrong_script = {"text": "किसी", "confidence": 88, "language": "eng"}
        self.assertGreater(_candidate_score(hindi), _candidate_score(wrong_script))

    def test_ocr_rejects_unsupported_language(self):
        response = self.client.post(
            "/api/ocr",
            data={"lang": "unsupported"},
            files={"file": ("sample.png", self.png_bytes(), "image/png")},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Supported OCR languages", response.json()["detail"])


    def test_document_structure_enriches_ocr_lines_with_layout_and_style(self):
        from unittest.mock import patch
        fake_results = [
            {"type": "line", "text": "Main heading", "confidence": 90,
             "bbox": [10, 8, 110, 18], "font_height": 18},
            {"type": "line", "text": "Body text", "confidence": 85,
             "bbox": [12, 45, 100, 12], "font_height": 12},
            {"type": "word", "text": "Body", "confidence": 85,
             "bbox": [12, 45, 35, 12], "font_height": 12},
        ]
        with (
            patch("web_app.extract_ocr_results", return_value=fake_results),
            patch("web_app.estimate_text_style", return_value={"text_color": "#202020", "background_color": "#ffffff", "font_size": 15, "alignment": "left"}),
        ):
            response = self.client.post(
                "/api/document/structure",
                data={"lang": "eng", "min_confidence": "20"},
                files={"file": ("sample.png", self.png_bytes(), "image/png")},
            )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["summary"]["text_lines"], 2)
        heading = next(item for item in payload["results"] if item["text"] == "Main heading")
        self.assertEqual(heading["layout"]["role"], "title")
        self.assertEqual(heading["style"]["text_color"], "#222222")
        self.assertIn("reading_order", heading["layout"])

    def test_document_structure_rejects_unsupported_language(self):
        response = self.client.post(
            "/api/document/structure",
            data={"lang": "fra"},
            files={"file": ("sample.png", self.png_bytes(), "image/png")},
        )
        self.assertEqual(response.status_code, 400)


    def test_document_structure_detects_ruled_table_and_maps_ocr_cells(self):
        import cv2
        import numpy as np
        from unittest.mock import patch
        pixels = np.full((160, 240, 3), 255, dtype=np.uint8)
        for x in (20, 120, 220):
            cv2.line(pixels, (x, 20), (x, 120), (0, 0, 0), 2)
        for y in (20, 70, 120):
            cv2.line(pixels, (20, y), (220, y), (0, 0, 0), 2)
        buffer = io.BytesIO()
        Image.fromarray(pixels).save(buffer, format="PNG")
        fake_results = [
            {"type": "line", "text": "Name", "confidence": 90, "bbox": [30, 32, 45, 18], "font_height": 18},
            {"type": "line", "text": "Age", "confidence": 90, "bbox": [135, 32, 35, 18], "font_height": 18},
            {"type": "line", "text": "Anmol", "confidence": 90, "bbox": [30, 82, 55, 18], "font_height": 18},
        ]
        with (
            patch("web_app.extract_ocr_results", return_value=fake_results),
            patch("web_app.estimate_text_style", return_value={"text_color": "#202020", "background_color": "#ffffff", "font_size": 15, "alignment": "left"}),
        ):
            response = self.client.post(
                "/api/document/structure",
                data={"lang": "eng", "min_confidence": "20"},
                files={"file": ("table.png", buffer.getvalue(), "image/png")},
            )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertGreaterEqual(payload["summary"]["tables_detected"], 1)
        table = payload["tables"][0]
        self.assertEqual(table["rows"], 2)
        self.assertEqual(table["columns"], 2)
        self.assertEqual(table["cells"][0]["text"], "Name")
        self.assertEqual(table["cells"][1]["text"], "Age")
        self.assertEqual(table["cells"][2]["text"], "Anmol")

    def test_reject_unsupported_file_extension(self):
        response = self.client.post(
            "/api/open",
            files={"file": ("malware.exe", b"not an image", "application/octet-stream")},
        )
        self.assertEqual(response.status_code, 415)



    def test_editable_docx_export_returns_native_word_document_and_reference_image(self):
        from unittest.mock import patch
        fake_results = [
            {"type": "line", "text": "Invoice Number 123", "confidence": 92,
             "bbox": [12, 18, 120, 18], "font_height": 18},
            {"type": "line", "text": "Amount 500", "confidence": 88,
             "bbox": [12, 55, 90, 14], "font_height": 14},
        ]
        with patch("web_app.extract_ocr_results", return_value=fake_results), \
             patch("web_app.estimate_text_style", return_value={"text_color": "#202020", "background_color": "#ffffff", "font_size": 14, "alignment": "left"}):
            response = self.client.post(
                "/api/export/docx",
                data={"lang": "eng", "min_confidence": "20"},
                files={"file": ("invoice.png", self.png_bytes(), "image/png")},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        self.assertTrue(response.content.startswith(b"PK"))
        from docx import Document
        document = Document(io.BytesIO(response.content))
        text = "\\n".join(paragraph.text for paragraph in document.paragraphs)
        self.assertIn("Invoice Number 123", text)
        self.assertIn("Amount 500", text)
        self.assertGreaterEqual(len(document.inline_shapes), 1)
        self.assertEqual(response.headers["x-docx-mode"], "editable-text-with-original-reference-and-preserved-codes")


    def test_editable_docx_preserves_detected_qr_and_excludes_code_ocr_text(self):
        from unittest.mock import patch
        fake_results = [
            {"type": "line", "text": "Header text", "confidence": 92,
             "bbox": [10, 8, 70, 14], "font_height": 14},
            {"type": "line", "text": "QR FALSE OCR", "confidence": 80,
             "bbox": [52, 52, 45, 12], "font_height": 12},
        ]
        code_crop = Image.new("RGB", (48, 48), "black")
        detected = [{"kind": "QR", "bbox": [48, 48, 56, 56], "image": code_crop}]
        with patch("web_app.extract_ocr_results", return_value=fake_results), \
             patch("web_app.estimate_text_style", return_value={"text_color": "#202020", "background_color": "#ffffff", "font_size": 12, "alignment": "left"}), \
             patch("web_app._detect_preserved_codes", return_value=detected), \
             patch("web_app._detect_shaded_regions", return_value=[]), \
             patch("web_app._detect_embedded_graphics", return_value=[]):
            response = self.client.post(
                "/api/export/docx",
                data={"lang": "eng", "min_confidence": "20"},
                files={"file": ("qr-page.png", self.png_bytes(), "image/png")},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["x-preserved-code-count"], "1")
        self.assertEqual(response.headers["x-preserved-code-types"], "QR")
        from docx import Document
        document = Document(io.BytesIO(response.content))
        editable_text = "\n".join(paragraph.text for paragraph in document.paragraphs)
        self.assertIn("Header text", editable_text)
        self.assertNotIn("QR FALSE OCR", editable_text)
        anchors = document.part._element.xpath(".//wp:anchor")
        self.assertEqual(len(anchors), 1)
        self.assertEqual(len(document.inline_shapes), 1)  # Unchanged source reference image.


    def test_editable_docx_applies_user_review_corrections(self):
        from unittest.mock import patch
        fake_results = [
            {"type": "line", "text": "Inv0ice Nurnber", "confidence": 65,
             "bbox": [10, 12, 120, 18], "font_height": 18},
            {"type": "line", "text": "Amount 5O0", "confidence": 72,
             "bbox": [10, 48, 90, 16], "font_height": 16},
        ]
        with patch("web_app.extract_ocr_results", return_value=fake_results), patch("web_app.estimate_text_style", return_value={"text_color": "#202020", "background_color": "#ffffff", "font_size": 13, "alignment": "left"}), patch("web_app._detect_preserved_codes", return_value=[]):
            response = self.client.post(
                "/api/export/docx",
                data={"lang": "eng", "min_confidence": "20",
                      "corrections": '[{"index":0,"text":"Invoice Number"},{"index":1,"text":"Amount 500"}]'},
                files={"file": ("review.png", self.png_bytes(), "image/png")},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["x-ocr-correction-count"], "2")
        from docx import Document
        document = Document(io.BytesIO(response.content))
        exported_text = "\\n".join(paragraph.text for paragraph in document.paragraphs)
        self.assertIn("Invoice Number", exported_text)
        self.assertIn("Amount 500", exported_text)
        self.assertNotIn("Inv0ice Nurnber", exported_text)

    def test_editable_docx_rejects_invalid_ocr_correction_index(self):
        response = self.client.post(
            "/api/export/docx",
            data={"lang": "eng", "corrections": '[{"index":9,"text":"bad"}]'},
            files={"file": ("review.png", self.png_bytes(), "image/png")},
        )
        self.assertEqual(response.status_code, 400)

    def test_editable_docx_export_rejects_unsupported_language(self):
        response = self.client.post(
            "/api/export/docx",
            data={"lang": "fra"},
            files={"file": ("sample.png", self.png_bytes(), "image/png")},
        )
        self.assertEqual(response.status_code, 400)

    def test_project_memory_persists_chat_edit_events_and_layer_state(self):
        created = self.client.post("/api/projects", json={"title": "Invoice editing session"})
        self.assertEqual(created.status_code, 200)
        project_id = created.json()["id"]

        chat = self.client.post(
            f"/api/projects/{project_id}/events",
            json={"event_type": "chat_message", "role": "user", "content": "Change heading to Invoice"},
        )
        self.assertEqual(chat.status_code, 200)
        self.assertTrue(chat.json()["saved"])

        applied = self.client.post(
            f"/api/projects/{project_id}/events",
            json={"event_type": "edit_applied", "content": "Applied heading replacement",
                  "payload": {"action": {"action": "replace_text", "layerId": "L1"}}},
        )
        self.assertEqual(applied.status_code, 200)

        state = self.client.put(
            f"/api/projects/{project_id}/state",
            json={"format": "pixelforge-project", "layers": [{"id": "L1", "type": "text", "text": "Invoice"}],
                  "sourceName": "invoice.png", "canvasWidth": 160, "canvasHeight": 100},
        )
        self.assertEqual(state.status_code, 200)

        restored = self.client.get(f"/api/projects/{project_id}")
        self.assertEqual(restored.status_code, 200)
        self.assertEqual(restored.json()["title"], "Invoice editing session")
        self.assertEqual(len(restored.json()["events"]), 2)
        self.assertEqual(restored.json()["events"][0]["content"], "Change heading to Invoice")
        self.assertEqual(restored.json()["state"]["layers"][0]["text"], "Invoice")
        self.assertEqual(restored.json()["state"]["sourceName"], "invoice.png")

    def test_project_memory_rejects_unsupported_event_type(self):
        created = self.client.post("/api/projects", json={"title": "Validation"})
        project_id = created.json()["id"]
        response = self.client.post(
            f"/api/projects/{project_id}/events",
            json={"event_type": "execute_shell", "content": "not allowed"},
        )
        self.assertEqual(response.status_code, 400)

    def test_project_memory_returns_404_for_unknown_project(self):
        response = self.client.get("/api/projects/not-a-real-project")
        self.assertEqual(response.status_code, 404)


    def test_inpaint_gradient_mode_reconstructs_smooth_background_and_reports_method(self):
        import numpy as np
        from PIL import Image
        height, width = 80, 120
        pixels = np.zeros((height, width, 3), dtype=np.uint8)
        for y in range(height):
            for x in range(width):
                pixels[y, x] = [min(255, 80 + x), min(255, 100 + y), 180]
        expected = pixels.copy()
        pixels[30:48, 42:78] = [10, 10, 10]
        source = io.BytesIO()
        Image.fromarray(pixels).save(source, format="PNG")
        response = self.client.post(
            "/api/inpaint",
            data={"x": "42", "y": "30", "width": "36", "height": "18", "padding": "12", "method": "gradient"},
            files={"file": ("gradient.png", source.getvalue(), "image/png")},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["x-background-restoration-method"], "gradient")
        restored = np.asarray(Image.open(io.BytesIO(response.content)).convert("RGB"))
        self.assertEqual(restored.shape, pixels.shape)
        self.assertFalse(np.array_equal(restored[30:48, 42:78], pixels[30:48, 42:78]))
        self.assertTrue(np.all(np.abs(restored[30:48, 42:78].astype(int) - expected[30:48, 42:78].astype(int)) < 45))


    def test_patch_reconstruction_finds_repeated_pattern_and_preserves_pixels_outside_mask(self):
        import numpy as np
        from PIL import Image
        height,width=120,180
        yy,xx=np.indices((height,width))
        pattern=((xx//8+yy//8)%2)*55+((xx%8)<2)*35
        pixels=np.stack([180+pattern,185+pattern,190+pattern],axis=2).clip(0,255).astype(np.uint8)
        expected=pixels.copy()
        pixels[48:68,72:108]=[12,12,12]
        source=io.BytesIO();Image.fromarray(pixels).save(source,format="PNG")
        response=self.client.post("/api/inpaint",data={"x":"72","y":"48","width":"36","height":"20","padding":"32","method":"patch"},files={"file":("pattern.png",source.getvalue(),"image/png")})
        self.assertEqual(response.status_code,200)
        self.assertIn(response.headers["x-background-restoration-method"],{"patch","patch-fallback-telea-ns"})
        restored=np.asarray(Image.open(io.BytesIO(response.content)).convert("RGB"))
        outside=np.ones((height,width),dtype=bool);outside[48:68,72:108]=False
        self.assertTrue(np.array_equal(restored[outside],expected[outside]))
        self.assertFalse(np.array_equal(restored[48:68,72:108],pixels[48:68,72:108]))

    def test_patch_reconstruction_helper_recovers_clean_exemplar(self):
        import numpy as np
        from web_app import _patch_texture_reconstruct_rgb
        yy,xx=np.indices((100,140))
        base=((xx//7+yy//7)%2)*80+((xx%7)<2)*40
        clean=np.stack([base+100,base+105,base+110],axis=2).clip(0,255).astype(np.uint8)
        damaged=clean.copy();damaged[38:54,54:82]=[0,0,0]
        result,score=_patch_texture_reconstruct_rgb(damaged,54,38,82,54)
        self.assertIsNotNone(result)
        self.assertIsNotNone(score)
        self.assertLess(float(np.mean(np.abs(result.astype(float)-clean[38:54,54:82].astype(float)))),25.0)


    def test_inpaint_rejects_unknown_reconstruction_method(self):
        response = self.client.post(
            "/api/inpaint",
            data={"x": "10", "y": "10", "width": "20", "height": "10", "method": "invented"},
            files={"file": ("sample.png", self.png_bytes(), "image/png")},
        )
        self.assertEqual(response.status_code, 400)

    def test_docx_coordinate_geometry_preserves_source_ratio_and_pixel_offsets(self):
        from pixelforge.docx_layout import calculate_page_geometry, pixel_box_to_word_points

        geometry = calculate_page_geometry(4000, 6000)
        self.assertAlmostEqual(
            geometry["page_width_inches"] / geometry["page_height_inches"],
            4000 / 6000,
            places=6,
        )
        self.assertLessEqual(geometry["page_height_inches"], 16.54)
        box = pixel_box_to_word_points([100, 200, 500, 80], 4000, geometry["scale_points_per_pixel"])
        self.assertAlmostEqual(box["left_points"], 100 * geometry["scale_points_per_pixel"])
        self.assertAlmostEqual(box["width_points"], 500 * geometry["scale_points_per_pixel"])
        self.assertAlmostEqual(box["right_points"], 3400 * geometry["scale_points_per_pixel"])

    def test_editable_docx_uses_coordinate_based_paragraph_geometry(self):
        from unittest.mock import patch
        from docx import Document
        from docx.shared import Pt
        from docx.enum.text import WD_LINE_SPACING

        fake_results = [
            {"type": "line", "text": "Positioned heading", "confidence": 95,
             "bbox": [20, 15, 100, 20], "font_height": 20},
        ]
        with (
            patch("web_app.extract_ocr_results", return_value=fake_results),
            patch("web_app.estimate_text_style", return_value={
                "text_color": "#202020", "background_color": "#ffffff",
                "font_size": 12, "alignment": "left"
            }),
            patch("web_app._detect_preserved_codes", return_value=[]),
        ):
            response = self.client.post(
                "/api/export/docx",
                data={"lang": "eng", "min_confidence": "20"},
                files={"file": ("positioned.png", self.png_bytes(), "image/png")},
            )
        self.assertEqual(response.status_code, 200)
        document = Document(io.BytesIO(response.content))
        paragraph = next(p for p in document.paragraphs if p.text == "Positioned heading")
        self.assertGreater(paragraph.paragraph_format.left_indent, Pt(0))
        self.assertGreater(paragraph.paragraph_format.right_indent, Pt(0))
        self.assertEqual(paragraph.paragraph_format.line_spacing_rule, WD_LINE_SPACING.EXACTLY)


    def test_editable_tables_are_inserted_in_page_flow_at_detected_position(self):
        from unittest.mock import patch
        from docx import Document

        detected_table = {
            "id": 0,
            "bbox": [30, 35, 100, 50],
            "rows": 2,
            "columns": 2,
            "cells": [
                {"row": 0, "column": 0, "bbox": [30, 35, 50, 25], "text": "Item"},
                {"row": 0, "column": 1, "bbox": [80, 35, 50, 25], "text": "Qty"},
                {"row": 1, "column": 0, "bbox": [30, 60, 50, 25], "text": "Cable"},
                {"row": 1, "column": 1, "bbox": [80, 60, 50, 25], "text": "12"},
            ],
            "detection": "test",
        }
        with (
            patch("web_app.extract_ocr_results", return_value=[]),
            patch("web_app._detect_table_structures", return_value=[detected_table]),
            patch("web_app._detect_preserved_codes", return_value=[]),
        ):
            response = self.client.post(
                "/api/export/docx",
                data={"lang": "eng", "min_confidence": "20"},
                files={"file": ("table.png", self.png_bytes(), "image/png")},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["X-Detected-Table-Count"], "1")
        document = Document(io.BytesIO(response.content))
        self.assertEqual(len(document.tables), 1)
        word_table = document.tables[0]
        self.assertEqual(word_table.cell(0, 0).text, "Item")
        self.assertEqual(word_table.cell(1, 1).text, "12")
        table_properties = word_table._tbl.tblPr
        self.assertIsNotNone(table_properties.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}tblInd"))
        self.assertNotIn("Detected editable tables", [paragraph.text for paragraph in document.paragraphs])


    def test_detected_horizontal_and_vertical_rules_export_as_editable_word_borders(self):
        from unittest.mock import patch
        from docx import Document
        from docx.oxml.ns import qn

        rules = [
            {"orientation": "horizontal", "bbox": [10, 20, 100, 2], "thickness": 2},
            {"orientation": "vertical", "bbox": [50, 30, 2, 60], "thickness": 2},
        ]
        with (
            patch("web_app.extract_ocr_results", return_value=[]),
            patch("web_app._detect_table_structures", return_value=[]),
            patch("web_app._detect_rule_segments", return_value=rules),
            patch("web_app._detect_preserved_codes", return_value=[]),
        ):
            response = self.client.post(
                "/api/export/docx",
                data={"lang": "eng", "min_confidence": "20"},
                files={"file": ("rules.png", self.png_bytes(), "image/png")},
            )
        self.assertEqual(response.status_code, 200)
        document = Document(io.BytesIO(response.content))
        borders = [
            paragraph._p.pPr.find(qn("w:pBdr"))
            for paragraph in document.paragraphs
            if paragraph._p.pPr is not None and paragraph._p.pPr.find(qn("w:pBdr")) is not None
        ]
        self.assertEqual(len(borders), 2)
        self.assertIsNotNone(borders[0].find(qn("w:top")))
        self.assertIsNotNone(borders[1].find(qn("w:left")))


    def test_detected_shaded_regions_export_as_editable_word_cells(self):
        from unittest.mock import patch
        from docx import Document
        from docx.oxml.ns import qn

        regions = [{"bbox": [25, 30, 120, 24], "fill": "DDEEFF",
                    "confidence": "conservative-flat-region"}]
        with (
            patch("web_app.extract_ocr_results", return_value=[]),
            patch("web_app._detect_table_structures", return_value=[]),
            patch("web_app._detect_rule_segments", return_value=[]),
            patch("web_app._detect_preserved_codes", return_value=[]),
            patch("web_app._detect_shaded_regions", return_value=regions),
        ):
            response = self.client.post(
                "/api/export/docx",
                data={"lang": "eng", "min_confidence": "20"},
                files={"file": ("shading.png", self.png_bytes(), "image/png")},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["X-Shaded-Region-Count"], "1")
        document = Document(io.BytesIO(response.content))
        shaded_cells = [
            cell for table in document.tables for row in table.rows for cell in row.cells
            if cell._tc.tcPr.find(qn("w:shd")) is not None
        ]
        self.assertEqual(len(shaded_cells), 1)
        self.assertEqual(shaded_cells[0]._tc.tcPr.find(qn("w:shd")).get(qn("w:fill")), "DDEEFF")


    def test_embedded_graphic_detector_extracts_large_coloured_region(self):
        from PIL import Image, ImageDraw
        from web_app import _detect_embedded_graphics

        image = Image.new("RGB", (320, 240), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((40, 45, 112, 112), fill="#2656b8")
        draw.ellipse((57, 61, 96, 100), fill="#f2c94c")
        detected = _detect_embedded_graphics(image, [], [], [], [], [])
        self.assertEqual(len(detected), 1)
        self.assertEqual(detected[0]["kind"], "graphic")
        x, y, width, height = detected[0]["bbox"]
        self.assertLessEqual(x, 40)
        self.assertLessEqual(y, 45)
        self.assertGreaterEqual(x + width, 112)
        self.assertGreaterEqual(y + height, 112)
        self.assertEqual(detected[0]["image"].size, (width, height))

    def test_editable_docx_embeds_detected_graphic_as_independent_image(self):
        from unittest.mock import patch
        from PIL import Image
        from docx import Document

        graphic_image = Image.new("RGB", (40, 30), "#336699")
        graphics = [{
            "kind": "graphic", "bbox": [25, 30, 40, 30],
            "image": graphic_image, "edge_density": 0.12,
        }]
        with (
            patch("web_app.extract_ocr_results", return_value=[]),
            patch("web_app._detect_table_structures", return_value=[]),
            patch("web_app._detect_rule_segments", return_value=[]),
            patch("web_app._detect_preserved_codes", return_value=[]),
            patch("web_app._detect_shaded_regions", return_value=[]),
            patch("web_app._detect_embedded_graphics", return_value=graphics),
        ):
            response = self.client.post(
                "/api/export/docx",
                data={"lang": "eng", "min_confidence": "20"},
                files={"file": ("graphic.png", self.png_bytes(), "image/png")},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["X-Preserved-Graphic-Count"], "1")
        document = Document(io.BytesIO(response.content))
        anchors = document.part._element.xpath(".//wp:anchor")
        self.assertEqual(len(anchors), 1)
        self.assertEqual(len(document.inline_shapes), 1)  # Unchanged reference image.
        self.assertGreater(int(anchors[0].find("{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent").get("cx")), 0)
        horizontal = anchors[0].find("{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}positionH")
        vertical = anchors[0].find("{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}positionV")
        self.assertIsNotNone(horizontal)
        self.assertIsNotNone(vertical)




    def test_embedded_graphic_detector_does_not_merge_logo_with_nearby_ocr_text(self):
        from PIL import Image, ImageDraw
        from web_app import _detect_embedded_graphics

        image = Image.new("RGB", (1800, 900), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((200, 300, 260, 340), fill="#1d4f91")
        draw.rectangle((268, 300, 328, 340), fill="#d49b27")
        draw.text((365, 305), "NEARBY LABEL", fill="#202020")
        ocr_lines = [{"bbox": [363, 298, 180, 55], "text": "NEARBY LABEL"}]

        detected = _detect_embedded_graphics(image, ocr_lines, [], [], [], [])

        self.assertEqual(len(detected), 1)
        x, y, width, height = detected[0]["bbox"]
        self.assertLessEqual(x, 200)
        self.assertGreaterEqual(x + width, 328)
        self.assertLess(x + width, 363)
        self.assertTrue(detected[0]["white_background"])

    def test_embedded_graphic_detector_groups_disconnected_white_background_logo_marks(self):
        from PIL import Image, ImageDraw
        from web_app import _detect_embedded_graphics

        image = Image.new("RGB", (320, 240), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((60, 70, 82, 94), fill="#1d4f91")
        draw.rectangle((88, 70, 110, 94), fill="#d49b27")
        draw.ellipse((68, 78, 75, 86), fill="white")
        detected = _detect_embedded_graphics(image, [], [], [], [], [])
        self.assertEqual(len(detected), 1)
        self.assertTrue(detected[0]["white_background"])
        x, y, width, height = detected[0]["bbox"]
        self.assertLessEqual(x, 60)
        self.assertLessEqual(y, 70)
        self.assertGreaterEqual(x + width, 110)
        self.assertGreaterEqual(y + height, 94)
        self.assertEqual(detected[0]["image"].size, (width, height))



if __name__ == "__main__":
    unittest.main()
