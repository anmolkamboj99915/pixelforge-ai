from pathlib import Path
from PIL import Image
import pytesseract

def extract_text_boxes(path, page_index=0):
    if path is None:
        raise RuntimeError("Save or open an image file before running OCR.")
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        import fitz
        with fitz.open(str(path)) as doc:
            if not 0 <= page_index < len(doc):
                raise IndexError(f"PDF page index {page_index} is out of range.")
            pix = doc[page_index].get_pixmap(matrix=fitz.Matrix(1.7, 1.7), alpha=False)
            image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    else:
        image = Image.open(path).convert("RGB")
    data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
    results = []
    for i, text in enumerate(data["text"]):
        text = text.strip()
        if text and float(data["conf"][i]) > 35:
            results.append((text, data["left"][i], data["top"][i]))
    return results
