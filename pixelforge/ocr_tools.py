from collections import defaultdict
from pathlib import Path

from PIL import Image
import numpy as np
import pytesseract


def _load_image(path, page_index=0, pdf_scale=1.7):
    if path is None:
        raise RuntimeError("Save or open an image file before running OCR.")
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        import fitz
        with fitz.open(str(path)) as doc:
            if not 0 <= page_index < len(doc):
                raise IndexError(f"PDF page index {page_index} is out of range.")
            pix = doc[page_index].get_pixmap(matrix=fitz.Matrix(pdf_scale, pdf_scale), alpha=False)
            return Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    return Image.open(path).convert("RGB")


def _int_value(data, key, index, default=0):
    try:
        return int(data.get(key, [])[index])
    except (IndexError, KeyError, TypeError, ValueError):
        return default


def _float_value(data, key, index, default=0.0):
    try:
        return float(data.get(key, [])[index])
    except (IndexError, KeyError, TypeError, ValueError):
        return default


def extract_ocr_results(path, page_index=0, min_confidence=35, pdf_scale=1.7, lang='eng'):
    """Return OCR words plus reconstructed line and paragraph groups.

    Coordinates are in pixels of the loaded image (PDF pages use pdf_scale).
    Confidence is Tesseract's word confidence; group confidence is the mean.
    """
    image = _load_image(path, page_index=page_index, pdf_scale=pdf_scale)
    data = pytesseract.image_to_data(image, lang=lang, output_type=pytesseract.Output.DICT)
    words = []
    lines = defaultdict(list)
    paragraphs = defaultdict(list)

    for index, raw_text in enumerate(data.get("text", [])):
        text = str(raw_text).strip()
        confidence = _float_value(data, "conf", index, -1.0)
        if not text or confidence < min_confidence:
            continue
        x = _int_value(data, "left", index)
        y = _int_value(data, "top", index)
        width = _int_value(data, "width", index)
        height = _int_value(data, "height", index)
        block = _int_value(data, "block_num", index)
        paragraph = _int_value(data, "par_num", index)
        line = _int_value(data, "line_num", index)
        word = {
            "type": "word", "text": text, "confidence": confidence,
            "bbox": [x, y, width, height],
            "font_height": height,
            "hierarchy": {"block": block, "paragraph": paragraph, "line": line,
                          "word": _int_value(data, "word_num", index)},
        }
        words.append(word)
        lines[(block, paragraph, line)].append(word)
        paragraphs[(block, paragraph)].append(word)

    results = list(words)
    for key, group_words in lines.items():
        results.append(_make_group("line", group_words, key))
    for key, group_words in paragraphs.items():
        results.append(_make_group("paragraph", group_words, key))

    order = {"paragraph": 0, "line": 1, "word": 2}
    results.sort(key=lambda item: (item["bbox"][1], item["bbox"][0], order[item["type"]]))
    return results


def _make_group(group_type, words, hierarchy_key):
    left = min(item["bbox"][0] for item in words)
    top = min(item["bbox"][1] for item in words)
    right = max(item["bbox"][0] + item["bbox"][2] for item in words)
    bottom = max(item["bbox"][1] + item["bbox"][3] for item in words)
    return {
        "type": group_type,
        "text": " ".join(item["text"] for item in words),
        "confidence": sum(item["confidence"] for item in words) / len(words),
        "bbox": [left, top, right - left, bottom - top],
        "font_height": sum(item["bbox"][3] for item in words) / len(words),
        "hierarchy": {"group": list(hierarchy_key)},
    }



def inpaint_text_region(path, bbox, page_index=0, pdf_scale=1.7, padding=2, radius=3.0):
    """Return an inpainted PIL crop and its (left, top) canvas position.

    The OCR box is treated as the text mask. Inpainting is approximate and
    works best when the surrounding pixels provide useful background context.
    """
    import cv2

    image = np.asarray(_load_image(path, page_index=page_index, pdf_scale=pdf_scale).convert("RGB"))
    image_height, image_width = image.shape[:2]
    x, y, width, height = [int(round(float(value))) for value in bbox]
    if width <= 0 or height <= 0:
        raise ValueError("OCR bounding box must have positive width and height.")
    left = max(0, x - max(0, int(padding)))
    top = max(0, y - max(0, int(padding)))
    right = min(image_width, x + width + max(0, int(padding)))
    bottom = min(image_height, y + height + max(0, int(padding)))
    if right <= left or bottom <= top:
        raise ValueError("OCR bounding box is outside the source image.")

    crop = image[top:bottom, left:right].copy()
    mask = np.zeros(crop.shape[:2], dtype=np.uint8)
    mask_top = max(0, y - top)
    mask_left = max(0, x - left)
    mask_bottom = min(crop.shape[0], y + height - top)
    mask_right = min(crop.shape[1], x + width - left)
    mask[mask_top:mask_bottom, mask_left:mask_right] = 255
    method = cv2.INPAINT_TELEA
    restored = cv2.inpaint(cv2.cvtColor(crop, cv2.COLOR_RGB2BGR), mask, float(radius), method)
    restored = cv2.cvtColor(restored, cv2.COLOR_BGR2RGB)
    return Image.fromarray(restored), (left, top)
def extract_text_boxes(path, page_index=0):
    """Backward-compatible word-only OCR result: (text, x, y) tuples."""
    return [
        (item["text"], item["bbox"][0], item["bbox"][1])
        for item in extract_ocr_results(path, page_index=page_index)
        if item["type"] == "word"
    ]


def estimate_text_style(path, bbox, page_index=0, pdf_scale=1.7):
    """Estimate replacement colours and size from pixels around an OCR box.

    This is a visual approximation, not original font/style recovery.
    """
    image = np.asarray(_load_image(path, page_index=page_index, pdf_scale=pdf_scale).convert("RGB"))
    image_height, image_width = image.shape[:2]
    x, y, width, height = [int(value) for value in bbox]
    left, top = max(0, x), max(0, y)
    right, bottom = min(image_width, x + width), min(image_height, y + height)
    if right <= left or bottom <= top:
        raise ValueError("OCR bounding box is outside the source image.")

    pad = max(3, min(12, int(max(1, height) * 0.25)))
    outer_left, outer_top = max(0, left - pad), max(0, top - pad)
    outer_right, outer_bottom = min(image_width, right + pad), min(image_height, bottom + pad)
    border = image[outer_top:outer_bottom, outer_left:outer_right]
    mask = np.ones(border.shape[:2], dtype=bool)
    mask[top - outer_top:bottom - outer_top, left - outer_left:right - outer_left] = False
    background_pixels = border[mask]
    if background_pixels.size == 0:
        background_pixels = border.reshape(-1, 3)
    background = np.median(background_pixels, axis=0)

    text_pixels = image[top:bottom, left:right].reshape(-1, 3).astype(float)
    contrast = np.linalg.norm(text_pixels - background, axis=1)
    foreground_pixels = text_pixels[contrast >= 35]
    foreground = (
        np.median(foreground_pixels, axis=0)
        if foreground_pixels.size
        else np.array([32.0, 32.0, 32.0])
    )

    def to_hex(rgb):
        channels = np.clip(np.rint(rgb), 0, 255).astype(int)
        return "#" + "".join(f"{channel:02x}" for channel in channels)

    return {
        "background_color": to_hex(background),
        "text_color": to_hex(foreground),
        "font_size": max(6, int(round(height * 0.85))),
        "alignment": "left",
        "bbox": [left, top, right - left, bottom - top],
    }
