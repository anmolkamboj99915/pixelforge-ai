import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image, ImageDraw
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QGraphicsPixmapItem,
    QGraphicsTextItem,
    QListWidgetItem,
)

from pixelforge.main_window import MainWindow


class MainWindowSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_window_initializes_and_builds_editor(self):
        window = MainWindow()
        try:
            self.assertEqual(window.windowTitle(), "PixelForge Studio")
            self.assertIsNotNone(window.view)
            self.assertIsNotNone(window.layers_list)
            self.assertGreater(len(window.findChildren(type(window.view))), 0)
        finally:
            window.close()

    @patch("pixelforge.main_window.QInputDialog.getMultiLineText",
           return_value=("Replaced heading", True))
    def test_ocr_replacement_adds_inpainted_and_editable_layers(self, prompt):
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = Path(temp_dir) / "source.png"
            source = Image.new("RGB", (120, 80), "#eeeeee")
            ImageDraw.Draw(source).rectangle((30, 30, 49, 41), fill="#111111")
            source.save(image_path)

            window = MainWindow()
            try:
                window.current_path = image_path
                window.set_base_pixmap(QPixmap(str(image_path)))
                result = {
                    "type": "word",
                    "text": "Original",
                    "bbox": [30, 30, 20, 12],
                    "font_height": 12,
                }
                row = QListWidgetItem("Original OCR result")
                row.setData(Qt.UserRole, result)
                dialog = QDialog(window)

                window.replace_ocr_selection(row, dialog)

                self.assertEqual(len(window.layers), 2)
                self.assertIsInstance(window.layers[0], QGraphicsPixmapItem)
                self.assertIsInstance(window.layers[1], QGraphicsTextItem)
                self.assertEqual(window.layers[1].toPlainText(), "Replaced heading")
                self.assertFalse(window.render_scene().isNull())
                self.assertEqual(len(window.undo_stack), 1)
                prompt.assert_called_once()
            finally:
                window.close()


if __name__ == "__main__":
    unittest.main()
