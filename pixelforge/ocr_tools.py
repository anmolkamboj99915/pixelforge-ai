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


def _script_kind(text):
    """Classify Devanagari versus Latin text without guessing its meaning."""
    has_devanagari = any("\u0900" <= char <= "\u097f" for char in text)
    has_latin = any("a" <= char.lower() <= "z" for char in text)
    if has_devanagari and has_latin:
        return "mixed"
    if has_devanagari:
        return "hin"
    if has_latin:
        return "eng"
    return "other"


def _candidate_score(candidate):
    score = float(candidate["confidence"])
    script = _script_kind(candidate["text"])
    language = candidate["language"]
    if language == "eng" and script == "hin":
        score -= 22
    elif language == "hin" and script == "eng":
        score -= 14
    elif language == "eng+hin":
        score += 2
    return score


def _box_iou(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    left, top = max(ax, bx), max(ay, by)
    right, bottom = min(ax + aw, bx + bw), min(ay + ah, by + bh)
    intersection = max(0, right - left) * max(0, bottom - top)
    union = aw * ah + bw * bh - intersection
    return intersection / union if union else 0.0


def _ocr_variants(image):
    """Create restrained OCR-only variants while keeping source coordinates recoverable."""
    import cv2

    rgb = np.asarray(image.convert("RGB"))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    # Upscale small text before recognition; cap dimensions to control CPU/memory.
    scale = min(2.0, 3000.0 / max(gray.shape))
    if scale > 1.0:
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    else:
        scale = 1.0
    variants = [("gray", gray)]
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    sharpened = cv2.addWeighted(clahe, 1.35, cv2.GaussianBlur(clahe, (0, 0), 1.0), -0.35, 0)
    variants.append(("contrast", sharpened))
    adaptive = cv2.adaptiveThreshold(
        clahe, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11
    )
    variants.append(("adaptive", adaptive))
    return variants, scale


def _ocr_tiles(image):
    """Return overlapping source-image regions for small headline/body text."""
    width, height = image.size
    if max(width, height) < 900 or min(width, height) < 420:
        return []
    overlap_x = int(width * 0.10)
    overlap_y = int(height * 0.10)
    mid_x, mid_y = width // 2, height // 2
    boxes = [
        (0, 0, min(width, mid_x + overlap_x), min(height, mid_y + overlap_y)),
        (max(0, mid_x - overlap_x), 0, width, min(height, mid_y + overlap_y)),
        (0, max(0, mid_y - overlap_y), min(width, mid_x + overlap_x), height),
        (max(0, mid_x - overlap_x), max(0, mid_y - overlap_y), width, height),
    ]
    return [(image.crop(box), box[0], box[1]) for box in boxes]


def _build_groups(words):
    """Reconstruct line and paragraph groups from merged word geometry."""
    ordered = sorted(words, key=lambda item: (item["bbox"][1] + item["bbox"][3] / 2, item["bbox"][0]))
    lines = []
    for word in ordered:
        x, y, width, height = word["bbox"]
        center = y + height / 2
        match = next((line for line in reversed(lines[-4:])
                      if abs(line["center"] - center) <= max(8, min(height, line["height"]) * 0.65)), None)
        if match is None:
            lines.append({"words": [word], "center": center, "height": height})
        else:
            match["words"].append(word)
            match["center"] = sum(w["bbox"][1] + w["bbox"][3] / 2 for w in match["words"]) / len(match["words"])
            match["height"] = max(match["height"], height)

    line_items = []
    for index, line in enumerate(lines):
        group = _make_group("line", sorted(line["words"], key=lambda item: item["bbox"][0]), (0, 0, index))
        group["language"] = "mixed" if len({w.get("language") for w in line["words"]}) > 1 else line["words"][0].get("language", "unknown")
        line_items.append(group)

    paragraphs = []
    for line in line_items:
        if not paragraphs:
            paragraphs.append([line])
            continue
        previous = paragraphs[-1][-1]
        gap = line["bbox"][1] - (previous["bbox"][1] + previous["bbox"][3])
        if gap <= max(12, previous["font_height"] * 1.2):
            paragraphs[-1].append(line)
        else:
            paragraphs.append([line])

    paragraph_items = []
    for index, group_lines in enumerate(paragraphs):
        paragraph_words = []
        for line in group_lines:
            paragraph_words.extend(
                word for word in words
                if word["bbox"][1] >= line["bbox"][1] - 2
                and word["bbox"][1] + word["bbox"][3] <= line["bbox"][1] + line["bbox"][3] + 2
                and _box_iou(word["bbox"], line["bbox"]) > 0.5
            )
        if paragraph_words:
            paragraph_items.append(_make_group("paragraph", paragraph_words, (0, index)))
    results = words + line_items + paragraph_items
    order = {"paragraph": 0, "line": 1, "word": 2}
    results.sort(key=lambda item: (item["bbox"][1], item["bbox"][0], order[item["type"]]))
    return results


def extract_ocr_results(path, page_index=0, min_confidence=20, pdf_scale=1.7, lang='eng'):
    """Multi-pass OCR with image preprocessing, language-specific passes and overlap de-duplication.

    All returned boxes are mapped back to the original loaded image coordinates.
    """
    image = _load_image(path, page_index=page_index, pdf_scale=pdf_scale)
    variants, scale = _ocr_variants(image)
    languages = ["eng", "hin", "eng+hin"] if lang == "eng+hin" else [lang]
    candidates = []
    regions = [(image, 0, 0, "full")]
    regions.extend((tile, x, y, f"tile{index + 1}") for index, (tile, x, y) in enumerate(_ocr_tiles(image)))
    for region_image, offset_x, offset_y, region_name in regions:
        region_variants, region_scale = _ocr_variants(region_image)
        # Full-page OCR gets layout and sparse-text modes. Cropped regions use
        # a focused block mode to improve small headline recognition efficiently.
        for variant_name, variant in region_variants:
            for language in languages:
                page_modes = (6, 11) if region_name == "full" else (6,)
                for psm in page_modes:
                    config = f"--oem 1 --psm {psm}"
                    data = pytesseract.image_to_data(
                        variant, lang=language, config=config, output_type=pytesseract.Output.DICT
                    )
                    for index, raw_text in enumerate(data.get("text", [])):
                        text = str(raw_text).strip()
                        confidence = _float_value(data, "conf", index, -1.0)
                        if not text or confidence < 0:
                            continue
                        x = _int_value(data, "left", index)
                        y = _int_value(data, "top", index)
                        width = _int_value(data, "width", index)
                        height = _int_value(data, "height", index)
                        if width <= 0 or height <= 0:
                            continue
                        bbox = [
                            int(round(x / region_scale + offset_x)),
                            int(round(y / region_scale + offset_y)),
                            max(1, int(round(width / region_scale))),
                            max(1, int(round(height / region_scale))),
                        ]
                        candidates.append({
                            "type": "word", "text": text, "confidence": confidence,
                            "bbox": bbox, "font_height": bbox[3], "language": language,
                            "ocr_pass": f"{region_name}/{variant_name}/psm{psm}",
                            "hierarchy": {"block": _int_value(data, "block_num", index),
                                          "paragraph": _int_value(data, "par_num", index),
                                          "line": _int_value(data, "line_num", index),
                                          "word": _int_value(data, "word_num", index)},
                        })

    # Merge duplicate boxes from preprocessing/language passes. Keep the strongest
    # candidate, but preserve distinct adjacent words even when their boxes touch.
    candidates.sort(key=_candidate_score, reverse=True)
    words = []
    for candidate in candidates:
        duplicate_index = next((i for i, existing in enumerate(words)
                                if _box_iou(candidate["bbox"], existing["bbox"]) >= 0.45), None)
        if duplicate_index is None:
            words.append(candidate)
        elif _candidate_score(candidate) > _candidate_score(words[duplicate_index]):
            words[duplicate_index] = candidate

    words = [word for word in words if word["confidence"] >= min_confidence]
    return _build_groups(words)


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
