# PixelForge Studio

[Open live project dashboard](https://anmolkamboj99915.github.io/pixelforge-ai/) · [![PixelForge CI](https://github.com/anmolkamboj99915/pixelforge-ai/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/anmolkamboj99915/pixelforge-ai/actions/workflows/ci.yml)

A local-first Windows desktop starter for image and PDF annotation/editing, built with Python and PySide6.

## Included
- Open PNG, JPG, BMP, TIFF, WEBP and PDF files.
- Save and reopen editable PixelForge project files (`.pfx`) with the canvas image and supported overlay layers.
- Navigate PDF pages.
- Paint-style canvas with zoom and fit-to-page.
- Select and move overlay layers.
- Freehand brush and eraser.
- Rectangle and ellipse annotations.
- Crop, rotate 90°, horizontal flip and vertical flip.
- Add and edit text overlay layers.
- Whiteout patches.
- Structured OCR with word, line and paragraph grouping, confidence scores and bounding boxes; selected results can be inserted as editable overlay text.
- OCR text replacement: reconstruct the detected text area with OpenCV Telea inpainting, then insert editable replacement text using estimated text colour and size. The reconstructed image patch is also retained as an editable project layer.
- Undo/redo using flattened image snapshots.
- Save/reopen text, rectangle, ellipse and freehand overlay layers in `.pfx` projects.
- Export the current edited page as PNG/JPEG.
- Preserve edits while navigating between pages in an open PDF.
- Export the complete PDF with edits applied to their corresponding pages.

## Requirements
- Windows 10/11
- Python 3.10–3.12 recommended
- Tesseract OCR executable (only required for OCR)

## Setup (PowerShell)
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

If PowerShell blocks activation:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## OCR setup
Install Tesseract OCR separately and ensure `tesseract.exe` is on PATH. If installed elsewhere, set `pytesseract.pytesseract.tesseract_cmd` in `pixelforge/ocr_tools.py`.

## Known limitations
- This is an early editor foundation, not a trained AI model.
- OCR detects words and groups them into lines and paragraphs using Tesseract layout metadata. It reports confidence and bounding boxes, but does not identify the original font family, reproduce exact typography, or reconstruct original PDF text objects.
- OCR replacement uses OpenCV Telea inpainting on the selected OCR bounding box. It is a local raster reconstruction, not semantic AI inpainting: large paragraphs, gradients, repeating patterns, overlapping graphics and complex backgrounds may produce blur or artifacts. Text colour and size are estimated; original font family and exact typography are not recovered. The underlying source pixels/text are not deleted; the reconstructed patch covers them visually.
- Text additions are overlays; they do not modify the underlying source text.
- Undo/redo uses flattened snapshots, so restoring history flattens prior overlay objects.
- PDF export rasterizes each page to preserve the visible edits and original page dimensions; exported text is not selectable/searchable.
- A `.pfx` project stores one canvas/page at a time. When saving from a multi-page PDF, it saves the currently displayed page and its supported overlay layers; it does not yet package the entire PDF or all page histories.
- AI inpainting/background reconstruction, automatic font matching, and direct PDF text-object editing are future milestones.
- Original source files are not overwritten. Keep a backup of important documents.
