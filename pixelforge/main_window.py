from pathlib import Path
from io import BytesIO
import fitz
from PySide6.QtCore import Qt, QPointF, QRectF, QBuffer, QIODevice
from PySide6.QtGui import QAction, QImage, QPixmap, QColor, QFont, QPainter, QPen, QPainterPath, QTransform
from PySide6.QtWidgets import (
    QMainWindow, QFileDialog, QMessageBox, QGraphicsView, QGraphicsScene,
    QGraphicsPixmapItem, QGraphicsTextItem, QGraphicsRectItem, QGraphicsEllipseItem,
    QGraphicsPathItem, QToolBar, QDockWidget, QListWidget, QListWidgetItem,
    QInputDialog, QColorDialog, QLabel, QVBoxLayout, QWidget, QPushButton,
    QHBoxLayout, QGraphicsItem, QDialog
)
from .ocr_tools import estimate_text_style, extract_ocr_results, inpaint_text_region
from .pdf_export import export_pdf_with_overrides
from .project_file import load_project, save_project as write_project


class EditorView(QGraphicsView):
    def __init__(self, scene, controller):
        super().__init__(scene, controller)
        self.controller = controller
        self.tool = "select"
        self.pen_color = QColor("#202020")
        self.pen_width = 4
        self.drawing = False
        self.origin = QPointF()
        self.preview = None
        self.path = None
        self.zoom_level = 0
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        self.setBackgroundBrush(QColor("#30343b"))
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setDragMode(QGraphicsView.RubberBandDrag)

    def set_tool(self, tool):
        self.tool = tool
        self.setDragMode(QGraphicsView.RubberBandDrag if tool == "select" else QGraphicsView.NoDrag)
        self.viewport().setCursor(Qt.ArrowCursor if tool == "select" else Qt.CrossCursor)

    def wheelEvent(self, event):
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        if -12 <= self.zoom_level + (1 if factor > 1 else -1) <= 30:
            self.zoom_level += 1 if factor > 1 else -1
            self.scale(factor, factor)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.tool in ("brush", "eraser", "rect", "ellipse", "crop"):
            self.drawing = True
            self.origin = self.mapToScene(event.position().toPoint())
            if self.tool != "crop":
                self.controller.push_undo()
            if self.tool in ("brush", "eraser"):
                self.path = QPainterPath(self.origin)
                self.preview = QGraphicsPathItem(self.path)
                color = Qt.white if self.tool == "eraser" else self.pen_color
                width = self.pen_width * (3 if self.tool == "eraser" else 1)
                self.preview.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            else:
                self.preview = QGraphicsRectItem() if self.tool in ("rect", "crop") else QGraphicsEllipseItem()
                if self.tool == "crop":
                    self.preview.setPen(QPen(QColor("#00aaff"), 2, Qt.DashLine))
                    self.preview.setBrush(QColor(0, 170, 255, 35))
                else:
                    self.preview.setPen(QPen(self.pen_color, self.pen_width))
                    self.preview.setBrush(Qt.NoBrush)
            self.preview.setZValue(1000)
            self.scene().addItem(self.preview)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.drawing and self.preview:
            point = self.mapToScene(event.position().toPoint())
            if self.tool in ("brush", "eraser"):
                self.path.lineTo(point)
                self.preview.setPath(self.path)
            else:
                self.preview.setRect(QRectF(self.origin, point).normalized())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.drawing and self.preview:
            if self.tool == "crop":
                rect = self.preview.rect().intersected(self.scene().sceneRect())
                self.scene().removeItem(self.preview)
                self.preview = None
                self.drawing = False
                self.controller.crop_to_rect(rect)
            else:
                self.controller.register_layer(self.preview, self.tool.title())
                self.preview = None
                self.drawing = False
            event.accept()
            return
        super().mouseReleaseEvent(event)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PixelForge Studio")
        self.resize(1400, 900)
        self.scene = QGraphicsScene(self)
        self.view = EditorView(self.scene, self)
        self.setCentralWidget(self.view)
        self.base_item = None
        self.current_path = None
        self.current_pdf = None
        self.pdf_page_index = 0
        self.page_count = 0
        self.pdf_page_edits = {}
        self.displayed_pdf_page_index = None
        self.layers = []
        self.undo_stack = []
        self.redo_stack = []
        self.max_history = 30
        self.build_toolbar()
        self.build_layers_panel()
        self.statusBar().showMessage("Open an image or PDF to begin")

    def action(self, bar, label, callback, shortcut=None):
        item = QAction(label, self)
        if shortcut:
            item.setShortcut(shortcut)
        item.triggered.connect(callback)
        bar.addAction(item)

    def build_toolbar(self):
        bar = QToolBar("Tools")
        bar.setMovable(False)
        self.addToolBar(bar)
        self.action(bar, "Open", self.open_file, "Ctrl+O")
        self.action(bar, "Open Project", self.open_project, "Ctrl+Shift+O")
        self.action(bar, "Save Project", self.save_project, "Ctrl+Alt+S")
        self.action(bar, "Save Image", self.save_image, "Ctrl+S")
        self.action(bar, "Export PDF", self.export_pdf, "Ctrl+Shift+S")
        bar.addSeparator()
        for label, tool, shortcut in [
            ("Select", "select", "V"), ("Brush", "brush", "B"), ("Eraser", "eraser", "E"),
            ("Rectangle", "rect", "R"), ("Ellipse", "ellipse", "O"), ("Crop", "crop", "C")
        ]:
            self.action(bar, label, lambda checked=False, t=tool: self.set_tool(t), shortcut)
        self.action(bar, "Rotate 90°", self.rotate_image)
        self.action(bar, "Flip H", lambda: self.flip_image(True))
        self.action(bar, "Flip V", lambda: self.flip_image(False))
        self.action(bar, "Add Text", self.add_text, "T")
        self.action(bar, "Whiteout", self.add_whiteout)
        self.action(bar, "Pen colour", self.choose_pen_color)
        self.action(bar, "Pen width", self.choose_pen_width)
        self.action(bar, "OCR", self.run_ocr)
        bar.addSeparator()
        self.action(bar, "Undo", self.undo, "Ctrl+Z")
        self.action(bar, "Redo", self.redo, "Ctrl+Y")
        self.action(bar, "Fit", self.fit_canvas, "Ctrl+0")
        self.action(bar, "Previous PDF Page", self.previous_page)
        self.action(bar, "Next PDF Page", self.next_page)

    def build_layers_panel(self):
        dock = QDockWidget("Layers", self)
        panel = QWidget()
        layout = QVBoxLayout(panel)
        self.layers_list = QListWidget()
        layout.addWidget(self.layers_list)
        hint = QLabel("Select an overlay and drag it on the canvas. Double-click a text layer to edit.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        dock.setWidget(panel)
        dock.setMinimumWidth(220)
        self.addDockWidget(Qt.RightDockWidgetArea, dock)
        self.layers_list.itemDoubleClicked.connect(self.edit_selected_text)

    def open_project(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open PixelForge project", "", "PixelForge project (*.pfx)"
        )
        if not path:
            return
        try:
            image, restored_layers = load_project(path)
        except Exception as exc:
            QMessageBox.warning(self, "Project open failed", str(exc))
            return

        if self.current_pdf is not None:
            self.current_pdf.close()
        self.current_pdf = None
        self.current_path = None
        self.pdf_page_edits.clear()
        self.displayed_pdf_page_index = None
        self.pdf_page_index = 0
        self.page_count = 0
        self.set_base_pixmap(QPixmap.fromImage(image))
        for item in restored_layers:
            self.scene.addItem(item)
            if isinstance(item, QGraphicsTextItem):
                label = "Text: " + item.toPlainText()[:24]
            elif isinstance(item, QGraphicsPixmapItem):
                label = "Reconstructed image patch"
            elif isinstance(item, QGraphicsPathItem):
                label = "Brush / Eraser path"
            elif isinstance(item, QGraphicsEllipseItem):
                label = "Ellipse"
            else:
                label = "Rectangle / Whiteout"
            self.register_layer(item, label)
        self.setWindowTitle(f"PixelForge Studio — {Path(path).name}")
        self.statusBar().showMessage(f"Opened project {path}")

    def save_project(self):
        if not self.base_item:
            QMessageBox.information(self, "Save project", "Open an image or PDF page first.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save PixelForge project", "edited.pfx", "PixelForge project (*.pfx)"
        )
        if not path:
            return
        if Path(path).suffix.lower() != ".pfx":
            path += ".pfx"
        try:
            base_image = self.base_item.pixmap().toImage()
            write_project(path, base_image, self.layers)
        except Exception as exc:
            QMessageBox.warning(self, "Project save failed", str(exc))
            return
        self.setWindowTitle(f"PixelForge Studio — {Path(path).name}")
        self.statusBar().showMessage(f"Saved editable project {path}")

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open image or PDF", "",
            "Supported files (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp *.pdf)")
        if not path:
            return
        if self.current_pdf is not None:
            self.current_pdf.close()
        self.current_path = Path(path)
        self.current_pdf = None
        self.pdf_page_edits.clear()
        self.displayed_pdf_page_index = None
        self.pdf_page_index = 0
        if self.current_path.suffix.lower() == ".pdf":
            self.current_pdf = fitz.open(path)
            self.page_count = len(self.current_pdf)
            self.load_pdf_page(0)
        else:
            pixmap = QPixmap(path)
            if pixmap.isNull():
                QMessageBox.warning(self, "Open failed", "This image could not be opened.")
                return
            self.set_base_pixmap(pixmap)
        self.setWindowTitle(f"PixelForge Studio — {self.current_path.name}")

    def load_pdf_page(self, index):
        if not self.current_pdf or not 0 <= index < self.page_count:
            return
        if self.displayed_pdf_page_index is not None and self.base_item:
            current_image = self.render_scene()
            if current_image is not None:
                self.pdf_page_edits[self.displayed_pdf_page_index] = current_image.copy()
        self.pdf_page_index = index
        if index in self.pdf_page_edits:
            image = self.pdf_page_edits[index].copy()
        else:
            page = self.current_pdf[index]
            pix = page.get_pixmap(matrix=fitz.Matrix(1.7, 1.7), alpha=False)
            image = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888).copy()
        self.set_base_pixmap(QPixmap.fromImage(image))
        self.displayed_pdf_page_index = index
        self.statusBar().showMessage(f"PDF page {index + 1} of {self.page_count}")

    def set_base_pixmap(self, pixmap, clear_history=True):
        if clear_history:
            self.undo_stack.clear()
            self.redo_stack.clear()
        self.scene.clear()
        self.layers.clear()
        self.layers_list.clear()
        self.base_item = QGraphicsPixmapItem(pixmap)
        self.base_item.setZValue(-1000)
        self.scene.addItem(self.base_item)
        self.scene.setSceneRect(self.base_item.boundingRect())
        self.fit_canvas()

    def fit_canvas(self):
        if self.base_item:
            self.view.fitInView(self.base_item, Qt.KeepAspectRatio)

    def set_tool(self, tool):
        self.view.set_tool(tool)
        self.statusBar().showMessage(f"Tool: {tool}")

    def register_layer(self, item, label):
        item.setFlag(QGraphicsItem.ItemIsMovable, True)
        item.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.layers.append(item)
        row = QListWidgetItem(label)
        self.layers_list.addItem(row)
        self.layers_list.setCurrentItem(row)

    def add_text(self):
        if not self.base_item:
            return
        text, ok = QInputDialog.getMultiLineText(self, "Add text", "Text:")
        if not ok or not text:
            return
        self.push_undo()
        color = QColorDialog.getColor(QColor("#202020"), self, "Text colour")
        if not color.isValid():
            color = QColor("#202020")
        size, ok = QInputDialog.getInt(self, "Font size", "Size (px):", 28, 6, 240)
        if not ok:
            return
        item = QGraphicsTextItem(text)
        item.setDefaultTextColor(color)
        item.setFont(QFont("Arial", size))
        item.setPos(self.base_item.boundingRect().center())
        item.setTextInteractionFlags(Qt.TextEditorInteraction)
        self.scene.addItem(item)
        self.register_layer(item, "Text: " + text[:24])

    def add_whiteout(self):
        if not self.base_item:
            return
        self.push_undo()
        rect = self.base_item.boundingRect()
        item = QGraphicsRectItem(rect.width() * .2, rect.height() * .2, rect.width() * .3, rect.height() * .08)
        item.setBrush(Qt.white)
        item.setPen(QPen(Qt.white))
        self.scene.addItem(item)
        self.register_layer(item, "Whiteout patch")

    def edit_selected_text(self, row):
        index = self.layers_list.row(row)
        if 0 <= index < len(self.layers) and isinstance(self.layers[index], QGraphicsTextItem):
            item = self.layers[index]
            text, ok = QInputDialog.getMultiLineText(self, "Edit text", "Text:", item.toPlainText())
            if ok:
                self.push_undo()
                item.setPlainText(text)
                row.setText("Text: " + text[:24])

    def run_ocr(self):
        if not self.base_item:
            return
        if self.current_path is None:
            QMessageBox.information(self, "OCR", "OCR requires an opened image or PDF source file.")
            return
        try:
            results_data = extract_ocr_results(self.current_path, self.pdf_page_index)
            if not results_data:
                QMessageBox.information(self, "OCR", "No text detected above the confidence threshold.")
                return
            dialog = QDialog(self)
            dialog.setWindowTitle("Structured OCR results")
            dialog.resize(760, 520)
            layout = QVBoxLayout(dialog)
            layout.addWidget(QLabel(
                "Detected paragraphs, lines and words. Confidence is Tesseract's word score; "
                "group scores are averages. Select a result to insert it as editable text."
            ))
            results = QListWidget()
            for item in results_data:
                x, y, width, height = item["bbox"]
                label = (
                    f"[{item['type'].upper()}] {item['text']}  ·  "
                    f"{item['confidence']:.1f}%  ·  "
                    f"x={x}, y={y}, w={width}, h={height}"
                )
                row = QListWidgetItem(label)
                row.setData(Qt.UserRole, item)
                results.addItem(row)
            layout.addWidget(results)
            buttons = QHBoxLayout()
            add_button = QPushButton("Insert selected text layer")
            replace_button = QPushButton("Replace original text")
            close_button = QPushButton("Close")
            buttons.addWidget(add_button)
            buttons.addWidget(replace_button)
            buttons.addWidget(close_button)
            layout.addLayout(buttons)
            add_button.clicked.connect(lambda: self.add_ocr_selection(results.currentItem(), dialog))
            replace_button.clicked.connect(lambda: self.replace_ocr_selection(results.currentItem(), dialog))
            close_button.clicked.connect(dialog.accept)
            dialog.exec()
        except Exception as exc:
            QMessageBox.warning(self, "OCR unavailable", str(exc))

    def add_ocr_selection(self, row, dialog):
        if row is None:
            return
        result = row.data(Qt.UserRole)
        text = result["text"]
        x, y, width, height = result["bbox"]
        self.push_undo()
        item = QGraphicsTextItem(text)
        item.setDefaultTextColor(QColor("#202020"))
        font = QFont("Arial")
        font.setPixelSize(max(8, min(240, int(result.get("font_height", height) * 0.85))))
        item.setFont(font)
        item.setPos(float(x), float(y))
        item.setTextInteractionFlags(Qt.TextEditorInteraction)
        self.scene.addItem(item)
        self.register_layer(item, f"OCR {result['type']}: " + text[:24])
        dialog.accept()
    def replace_ocr_selection(self, row, dialog):
        if row is None:
            return
        if self.current_path is None:
            QMessageBox.information(self, "Replace OCR text", "The original image or PDF source is required.")
            return
        result = row.data(Qt.UserRole)
        x, y, width, height = result["bbox"]
        replacement, ok = QInputDialog.getMultiLineText(
            self, "Replace detected text", "Replacement text:", result["text"]
        )
        if not ok or not replacement:
            return
        try:
            style = estimate_text_style(
                self.current_path, result["bbox"], page_index=self.pdf_page_index
            )
            inpainted_crop, patch_origin = inpaint_text_region(
                self.current_path, result["bbox"], page_index=self.pdf_page_index
            )
            image_buffer = BytesIO()
            inpainted_crop.save(image_buffer, format="PNG")
            background_pixmap = QPixmap()
            if not background_pixmap.loadFromData(image_buffer.getvalue(), "PNG"):
                raise RuntimeError("Could not create the reconstructed background patch.")
        except Exception as exc:
            QMessageBox.warning(self, "Text replacement unavailable", str(exc))
            return

        self.push_undo()
        background_patch = QGraphicsPixmapItem(background_pixmap)
        background_patch.setPos(float(patch_origin[0]), float(patch_origin[1]))
        background_patch.setZValue(900)
        self.scene.addItem(background_patch)
        self.register_layer(background_patch, "OCR inpainted background")

        text_item = QGraphicsTextItem(replacement)
        text_item.setDefaultTextColor(QColor(style["text_color"]))
        font = QFont("Arial")
        font.setPixelSize(max(6, min(240, int(style["font_size"]))))
        text_item.setFont(font)
        text_item.setTextWidth(max(1.0, float(width)))
        text_item.setPos(float(x), float(y))
        text_item.setZValue(901)
        text_item.setTextInteractionFlags(Qt.TextEditorInteraction)
        self.scene.addItem(text_item)
        self.register_layer(text_item, "Replacement: " + replacement[:24])
        self.statusBar().showMessage(
            "OCR area reconstructed with OpenCV inpainting; replacement added as editable text. "
            "Review the reconstructed background, alignment and font size before export."
        )
        dialog.accept()
    def render_scene(self):
        if not self.base_item:
            return None
        rect = self.base_item.boundingRect()
        image = QImage(int(rect.width()), int(rect.height()), QImage.Format_ARGB32)
        image.fill(Qt.white)
        painter = QPainter(image)
        self.scene.render(painter, target=rect, source=rect)
        painter.end()
        return image

    def save_image(self):
        image = self.render_scene()
        if image is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save edited image", "edited.png",
            "PNG (*.png);;JPEG (*.jpg *.jpeg)")
        if path and not image.save(path):
            QMessageBox.warning(self, "Save failed", "Could not save the image.")
        elif path:
            self.statusBar().showMessage(f"Saved {path}")

    def export_pdf(self):
        image = self.render_scene()
        if image is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export PDF", "edited.pdf", "PDF (*.pdf)")
        if not path:
            return
        try:
            if self.current_pdf is not None:
                self.pdf_page_edits[self.pdf_page_index] = image.copy()
                overrides = {}
                for page_index, page_image in self.pdf_page_edits.items():
                    buffer = QBuffer()
                    buffer.open(QIODevice.WriteOnly)
                    page_image.save(buffer, "PNG")
                    overrides[page_index] = bytes(buffer.data())
                    buffer.close()
                export_pdf_with_overrides(self.current_path, path, overrides)
            else:
                temp = Path(path).with_suffix(".pixelforge-temp.png")
                if not image.save(str(temp), "PNG"):
                    raise RuntimeError("Could not render the edited page.")
                doc = fitz.open()
                try:
                    page = doc.new_page(width=image.width(), height=image.height())
                    page.insert_image(page.rect, filename=str(temp))
                    doc.save(path)
                finally:
                    doc.close()
                    temp.unlink(missing_ok=True)
        except Exception as exc:
            QMessageBox.warning(self, "PDF export failed", str(exc))
            return
        self.statusBar().showMessage(f"Exported {path}")

    def previous_page(self):
        if self.current_pdf and self.pdf_page_index > 0:
            self.load_pdf_page(self.pdf_page_index - 1)

    def next_page(self):
        if self.current_pdf and self.pdf_page_index + 1 < self.page_count:
            self.load_pdf_page(self.pdf_page_index + 1)

    def push_undo(self):
        image = self.render_scene()
        if image is not None:
            self.undo_stack.append(image.copy())
            self.undo_stack = self.undo_stack[-self.max_history:]
            self.redo_stack.clear()

    def restore_snapshot(self, image):
        self.set_base_pixmap(QPixmap.fromImage(image), clear_history=False)
        self.statusBar().showMessage("Restored flattened history snapshot")

    def undo(self):
        if not self.undo_stack:
            return
        current = self.render_scene()
        if current is not None:
            self.redo_stack.append(current.copy())
        self.restore_snapshot(self.undo_stack.pop())

    def redo(self):
        if not self.redo_stack:
            return
        current = self.render_scene()
        if current is not None:
            self.undo_stack.append(current.copy())
        self.restore_snapshot(self.redo_stack.pop())

    def crop_to_rect(self, rect):
        if not self.base_item or rect.isEmpty():
            return
        image = self.render_scene()
        x, y = max(0, int(rect.x())), max(0, int(rect.y()))
        w, h = min(image.width() - x, int(rect.width())), min(image.height() - y, int(rect.height()))
        if w < 2 or h < 2:
            return
        self.push_undo()
        self.set_base_pixmap(QPixmap.fromImage(image.copy(x, y, w, h)), clear_history=False)
        self.statusBar().showMessage(f"Cropped to {w} × {h}")

    def rotate_image(self):
        image = self.render_scene()
        if image is not None:
            self.push_undo()
            self.set_base_pixmap(QPixmap.fromImage(image.transformed(QTransform().rotate(90), Qt.SmoothTransformation)), clear_history=False)

    def flip_image(self, horizontal=True):
        image = self.render_scene()
        if image is not None:
            self.push_undo()
            self.set_base_pixmap(QPixmap.fromImage(image.mirrored(horizontal, not horizontal)), clear_history=False)

    def choose_pen_color(self):
        color = QColorDialog.getColor(self.view.pen_color, self, "Pen colour")
        if color.isValid():
            self.view.pen_color = color

    def choose_pen_width(self):
        width, ok = QInputDialog.getInt(self, "Pen width", "Width:", self.view.pen_width, 1, 80)
        if ok:
            self.view.pen_width = width
