import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor, QFont, QImage, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QGraphicsPathItem, QGraphicsPixmapItem, QGraphicsRectItem, QGraphicsTextItem

from pixelforge.project_file import load_project, save_project


class ProjectFileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_round_trip_preserves_canvas_and_editable_layers(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "sample.pfx"
            image = QImage(120, 80, QImage.Format_ARGB32)
            image.fill(QColor("#f4f4f4"))

            text = QGraphicsTextItem("Editable title")
            text.setDefaultTextColor(QColor("#123456"))
            text.setFont(QFont("Arial", 22))
            text.setPos(14, 19)

            rectangle = QGraphicsRectItem(2, 3, 30, 18)
            rectangle.setPen(QPen(QColor("#ff0000"), 3))
            rectangle.setPos(40, 10)

            path_item = QGraphicsPathItem()
            drawing = QPainterPath()
            drawing.moveTo(1, 2)
            drawing.lineTo(12, 16)
            path_item.setPath(drawing)
            path_item.setPen(QPen(QColor("#00aa00"), 4))

            save_project(path, image, [text, rectangle, path_item])
            restored_image, restored_layers = load_project(path)

            self.assertEqual((restored_image.width(), restored_image.height()), (120, 80))
            self.assertEqual(len(restored_layers), 3)
            self.assertIsInstance(restored_layers[0], QGraphicsTextItem)
            self.assertEqual(restored_layers[0].toPlainText(), "Editable title")
            self.assertEqual(restored_layers[0].pos().x(), 14)
            self.assertEqual(restored_layers[0].font().pointSize(), 22)
            self.assertIsInstance(restored_layers[1], QGraphicsRectItem)
            self.assertEqual(restored_layers[1].rect().width(), 30)
            self.assertIsInstance(restored_layers[2], QGraphicsPathItem)
            self.assertEqual(restored_layers[2].path().elementCount(), 2)

    def test_round_trip_preserves_inpainted_pixmap_layer(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "pixmap-layer.pfx"
            canvas = QImage(60, 40, QImage.Format_ARGB32)
            canvas.fill(QColor("white"))
            patch_image = QImage(12, 8, QImage.Format_ARGB32)
            patch_image.fill(QColor("#aabbcc"))
            layer = QGraphicsPixmapItem(QPixmap.fromImage(patch_image))
            layer.setPos(7, 9)

            save_project(path, canvas, [layer])
            _, restored_layers = load_project(path)

        self.assertEqual(len(restored_layers), 1)
        self.assertIsInstance(restored_layers[0], QGraphicsPixmapItem)
        self.assertEqual(restored_layers[0].pixmap().size().width(), 12)
        self.assertEqual(restored_layers[0].pos().x(), 7)
        self.assertEqual(restored_layers[0].pos().y(), 9)

    def test_rejects_non_pixelforge_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "invalid.pfx"
            path.write_text('{"format":"other","version":1}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_project(path)


if __name__ == "__main__":
    unittest.main()
