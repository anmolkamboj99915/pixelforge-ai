import base64
import json
from pathlib import Path

from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QPointF, QRectF
from PySide6.QtGui import QColor, QFont, QImage, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsPathItem,
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsTextItem,
)


PROJECT_VERSION = 1


def _image_to_base64(image):
    buffer = QBuffer()
    if not buffer.open(QIODevice.WriteOnly):
        raise RuntimeError("Could not open image buffer.")
    try:
        if not image.save(buffer, "PNG"):
            raise RuntimeError("Could not encode project image.")
        return bytes(buffer.data()).decode("latin1")
    finally:
        buffer.close()


def _image_from_base64(value):
    image = QImage.fromData(QByteArray(value.encode("latin1")), "PNG")
    if image.isNull():
        raise ValueError("The project contains an invalid canvas image.")
    return image


def _pen_to_dict(pen):
    return {
        "color": pen.color().name(QColor.HexArgb),
        "width": pen.widthF(),
        "style": pen.style().value,
        "cap": pen.capStyle().value,
        "join": pen.joinStyle().value,
    }


def _brush_to_dict(brush):
    return {
        "style": brush.style().value,
        "color": brush.color().name(QColor.HexArgb),
    }


def _common_item_data(item):
    return {
        "pos": [item.pos().x(), item.pos().y()],
        "rotation": item.rotation(),
        "scale": item.scale(),
        "z": item.zValue(),
        "pen": _pen_to_dict(item.pen()) if hasattr(item, "pen") else None,
        "brush": _brush_to_dict(item.brush()) if hasattr(item, "brush") else None,
    }


def _serialize_layer(item):
    data = _common_item_data(item)
    if isinstance(item, QGraphicsTextItem):
        data.update({
            "type": "text",
            "text": item.toPlainText(),
            "color": item.defaultTextColor().name(QColor.HexArgb),
            "font": item.font().toString(),
        })
    elif isinstance(item, QGraphicsPixmapItem):
        data.update({"type": "pixmap", "image": _image_to_base64(item.pixmap().toImage())})
    elif isinstance(item, QGraphicsRectItem):
        rect = item.rect()
        data.update({"type": "rect", "rect": [rect.x(), rect.y(), rect.width(), rect.height()]})
    elif isinstance(item, QGraphicsEllipseItem):
        rect = item.rect()
        data.update({"type": "ellipse", "rect": [rect.x(), rect.y(), rect.width(), rect.height()]})
    elif isinstance(item, QGraphicsPathItem):
        path = item.path()
        elements = [[path.elementAt(i).x, path.elementAt(i).y, path.elementAt(i).type.value]
                    for i in range(path.elementCount())]
        data.update({"type": "path", "elements": elements})
    else:
        raise TypeError(f"Unsupported layer type: {type(item).__name__}")
    return data


def save_project(path, base_image, layers):
    if base_image is None or base_image.isNull():
        raise ValueError("There is no canvas image to save.")
    document = {
        "format": "pixelforge-project",
        "version": PROJECT_VERSION,
        "canvas": _image_to_base64(base_image),
        "layers": [_serialize_layer(item) for item in layers],
    }
    path = Path(path)
    path.write_text(json.dumps(document, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return path


def _restore_pen(data):
    from PySide6.QtCore import Qt
    return QPen(
        QColor(data["color"]),
        float(data["width"]),
        Qt.PenStyle(data["style"]),
        Qt.PenCapStyle(data["cap"]),
        Qt.PenJoinStyle(data["join"]),
    )


def _restore_brush(data):
    from PySide6.QtGui import QBrush
    from PySide6.QtCore import Qt
    return QBrush(QColor(data["color"]), Qt.BrushStyle(data["style"]))


def _restore_layer(data):
    layer_type = data.get("type")
    if layer_type == "text":
        item = QGraphicsTextItem(data.get("text", ""))
        item.setDefaultTextColor(QColor(data["color"]))
        font = QFont()
        if not font.fromString(data["font"]):
            raise ValueError("The project contains an invalid text font.")
        item.setFont(font)
    elif layer_type == "pixmap":
        image = _image_from_base64(data.get("image", ""))
        item = QGraphicsPixmapItem(QPixmap.fromImage(image))
    elif layer_type in ("rect", "ellipse"):
        x, y, width, height = data["rect"]
        item = QGraphicsRectItem(QRectF(x, y, width, height)) if layer_type == "rect" else QGraphicsEllipseItem(QRectF(x, y, width, height))
        item.setPen(_restore_pen(data["pen"]))
        item.setBrush(_restore_brush(data["brush"]))
    elif layer_type == "path":
        path = QPainterPath()
        for index, x_y_type in enumerate(data.get("elements", [])):
            x, y, element_type = x_y_type
            if index == 0:
                path.moveTo(QPointF(x, y))
            else:
                path.lineTo(QPointF(x, y))
        item = QGraphicsPathItem(path)
        item.setPen(_restore_pen(data["pen"]))
    else:
        raise ValueError(f"Unsupported project layer type: {layer_type!r}")

    x, y = data["pos"]
    item.setPos(float(x), float(y))
    item.setRotation(float(data.get("rotation", 0)))
    item.setScale(float(data.get("scale", 1)))
    item.setZValue(float(data.get("z", 0)))
    return item


def load_project(path):
    path = Path(path)
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read PixelForge project: {exc}") from exc

    if document.get("format") != "pixelforge-project":
        raise ValueError("This file is not a PixelForge project.")
    if document.get("version") != PROJECT_VERSION:
        raise ValueError(f"Unsupported PixelForge project version: {document.get('version')!r}")

    image = _image_from_base64(document.get("canvas", ""))
    layers = [_restore_layer(item) for item in document.get("layers", [])]
    return image, layers
