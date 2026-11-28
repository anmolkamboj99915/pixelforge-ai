from pathlib import Path
from PIL import Image
import pytesseract

def extract_text_boxes(path):
    if path is None:
        raise RuntimeError("Save or open an image file before running OCR.")
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        import fitz
        doc = fitz.open(str(path))
        pix = doc[0].get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
        image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    else:
        image = Image.open(path).convert("RGB")
    data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
    results = []
    for i, text in enumerate(data["text"]):
        text = text.strip()
        if text and int(data["conf"][i]) > 35:
            results.append((text, data["left"][i], data["top"][i]))
    return results
