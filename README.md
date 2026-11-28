# PixelForge Studio

[Open live project dashboard](https://anmolkamboj99915.github.io/pixelforge-ai/) · [![PixelForge CI](https://github.com/anmolkamboj99915/pixelforge-ai/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/anmolkamboj99915/pixelforge-ai/actions/workflows/ci.yml)

A local-first Windows desktop starter for image and PDF annotation/editing, built with Python and PySide6.

## Included
- Open PNG, JPG, BMP, TIFF, WEBP and PDF files.
- Navigate PDF pages.
- Paint-style canvas with zoom and fit-to-page.
- Select and move overlay layers.
- Freehand brush and eraser.
- Rectangle and ellipse annotations.
- Crop, rotate 90°, horizontal flip and vertical flip.
- Add and edit text overlay layers.
- Whiteout patches.
- OCR text detection with selectable words that can be inserted as editable overlay text.
- Undo/redo using flattened image snapshots.
- Export the current edited page as PNG/JPEG or a single-page PDF.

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
- OCR currently detects words and positions. It does not reconstruct the original PDF text objects or guarantee original font, layout, colour or style.
- Text additions are overlays; they do not modify the underlying source text.
- Undo/redo uses flattened snapshots, so restoring history flattens prior overlay objects.
- Export currently flattens only the currently visible page. Multi-page batch export is not implemented.
- AI inpainting/background reconstruction, automatic font matching, and direct PDF text-object editing are future milestones.
- Original source files are not overwritten. Keep a backup of important documents.
