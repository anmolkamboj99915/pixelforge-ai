# PixelForge Studio

[Open live project dashboard](https://anmolkamboj99915.github.io/pixelforge-ai/) · [![PixelForge CI](https://github.com/anmolkamboj99915/pixelforge-ai/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/anmolkamboj99915/pixelforge-ai/actions/workflows/ci.yml)

A Python image and PDF annotation/editor project with both a Windows desktop application (PySide6) and a browser-based web edition.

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
- Image-to-Editable Word export creates native editable OCR text and detected native Word tables. It attempts to detect QR codes and barcodes and embeds their original pixel crops near their detected reading-order positions; the exact original image is also included on a separate reference page to retain logos, signatures, fine rules and visual details. Code detection depends on OpenCV build support and may miss low-resolution or distorted codes. Text positioning, font metrics, shading and table detection are approximations; the output is not a pixel-perfect reconstruction. Review and correct OCR before relying on the DOCX.
- This is an early editor foundation, not a trained AI model.
- OCR detects words and groups them into lines and paragraphs using Tesseract layout metadata. It reports confidence and bounding boxes, but does not identify the original font family, reproduce exact typography, or reconstruct original PDF text objects.
- OCR replacement uses OpenCV Telea inpainting on the selected OCR bounding box. It is a local raster reconstruction, not semantic AI inpainting: large paragraphs, gradients, repeating patterns, overlapping graphics and complex backgrounds may produce blur or artifacts. Text colour and size are estimated; original font family and exact typography are not recovered. The underlying source pixels/text are not deleted; the reconstructed patch covers them visually.
- Text additions are overlays; they do not modify the underlying source text.
- Undo/redo uses flattened snapshots, so restoring history flattens prior overlay objects.
- PDF export rasterizes each page to preserve the visible edits and original page dimensions; exported text is not selectable/searchable.
- A `.pfx` project stores one canvas/page at a time. When saving from a multi-page PDF, it saves the currently displayed page and its supported overlay layers; it does not yet package the entire PDF or all page histories.
- AI inpainting/background reconstruction, automatic font matching, and direct PDF text-object editing are future milestones.
- Original source files are not overwritten. Keep a backup of important documents.

## Run the web editor locally in VS Code (Windows)

The browser editor runs locally on your PC; Render is not required.

1. Clone or pull the latest `main` branch in VS Code.
2. Open the repository folder in VS Code.
3. Double-click `start_local.bat`, or run it from the VS Code PowerShell terminal:
   ```powershell
   .\start_local.bat
   ```
4. On first launch, the script creates `.venv`, installs `web_requirements.txt`, and creates `.env` from `.env.example` if needed.
5. Open `http://127.0.0.1:8000` in your browser. Keep the terminal running; press Ctrl+C to stop the server.

To start manually after setup:
```powershell
.\.venv\Scripts\python.exe -m uvicorn web_app:app --host 127.0.0.1 --port 8000 --reload
```

### Image to Editable Word (DOCX)

Use **Image → Editable Word (DOCX)** in the Export panel after opening an image or a PDF page. The exporter first opens an OCR review dialog where you can correct each detected line or leave it blank to omit it. Those corrections are applied to native editable Word text. Detected tables are converted to native Word tables with approximate positioning and text styling. It also attempts to detect QR codes and barcodes and embeds lossless crops near their approximate reading-order positions; the original full image remains on a separate reference page. It also embeds the original image unchanged on a separate reference page so QR codes, barcodes, logos, signatures, fine rules and background artwork remain intact. The original image is not silently replaced or discarded. OCR requires Tesseract and its selected language packs. This first reconstruction pass is not pixel-perfect: original fonts, exact spacing, complex shading and borderless tables may need manual correction. PDF uploads export the currently selected page image; use one page at a time.

### Persistent project memory and edit history

The local web editor stores project sessions in a SQLite database at `data/project_memory.sqlite3` (override the directory with `PIXELFORGE_DATA_DIR`). Each session stores the conversation, proposed/applied/cancelled AI edit events, timestamps and the latest editable layer state. The AI panel includes a saved-session selector and creates a new session with **+ New**. Sessions remain available after closing and restarting the local server.

When reopening a prior session, reopen the same source document (same filename, page and canvas dimensions) to restore its saved editable layers. For a complete portable document backup, continue to save the `.pfx` project: the history database stores conversation and layer metadata, not the original source image/PDF bytes. Keep the local `data/` directory backed up; it is excluded from Git.

### Local AI provider (optional)

Open the local `.env` file and set:
```dotenv
AI_API_KEY=your_private_provider_key
AI_MODEL=gpt-4o-mini
AI_BASE_URL=https://api.openai.com/v1
```
Restart the local server after changing these values. The key stays in the ignored local `.env` file and is not sent to browser JavaScript. Do not commit `.env` or paste the key into chat. Without a provider key, local deterministic editing commands remain available.

### OCR on Windows

Image/PDF editing works without Tesseract. OCR requires the Tesseract OCR application installed separately and available on Windows PATH. Restart the terminal after installing it. The dashboard health indicator reports OCR availability.

## Live web edition

Open the browser-based editor: https://pixelforge-studio-web.onrender.com/

The web edition is deployed as a Docker-based FastAPI service on Render. It supports image/PDF upload, multi-page PDF navigation, canvas annotations, crop/rotate/flip, text overlays, Tesseract OCR, OpenCV Telea text-area reconstruction, undo/redo, PNG/JPEG downloads and PDF export.

Web edition limits: 25 MB per upload, 40 megapixels per image/rendered page, and 100 PDF pages. Uploaded documents are processed in memory for the request and are not saved as permanent user files. The free Render service may sleep when idle and take time to wake. The browser edition is a separate implementation; it does not yet reproduce every desktop feature (including editable object layers and native `.pfx` project files).

### Conversational AI Edit Mode

PixelForge's AI Edit Mode uses an OpenAI-compatible chat-completions endpoint. Configure these environment variables on the server (for Render, open the service's **Environment** settings):

- `AI_API_KEY` — required provider API key. Keep it server-side; never put it in browser JavaScript or commit it.
- `AI_MODEL` — model name supported by your provider (default: `gpt-4o-mini`).
- `AI_BASE_URL` — optional API base URL (default: `https://api.openai.com/v1`; use a compatible provider's base URL if applicable).

After saving environment variables, redeploy the service. The editor checks `/api/health` and shows whether the provider is connected. Without a key, supported local commands remain available; free-form conversational AI is disabled. The model proposes one validated operation at a time and the browser applies it through the editable layer engine. It does not directly rewrite scanned page pixels.

### Coordinate-based editable Word reconstruction

The editable DOCX export now uses source-image pixel coordinates to position OCR text and preserved QR/barcode crops. It calculates a proportional Word page size, applies a single uniform pixel-to-point scale, and maps each text line's left/right offsets and line height into Word paragraph geometry. Detected text background shading is retained where the OCR style estimator can measure it. This improves relative placement over a simple reading-order export.

This remains a reconstruction, not recovery of the original source file: font families, vector rules, logos and arbitrary shapes are not inferred as native editable objects. Detected ruled tables are inserted into the reconstructed page flow at their detected vertical position, with a calculated left indent, editable cells, estimated column widths and row heights, and measured cell shading. Word's document-flow layout makes placement approximate rather than absolute floating positioning. Long horizontal and vertical rules detected outside ruled tables are now represented by editable Word paragraph borders with source-coordinate spacing and approximate thickness. The unchanged source image remains the fidelity reference.


### Editable shaded-region reconstruction

The DOCX exporter makes a conservative pass for broad, nearly uniform pastel or light-grey rectangular fills outside detected tables, rules and preserved codes. Accepted regions are represented as native one-cell Word tables with editable cell shading and approximate source-coordinate width, height and position. Gradients, photographs, patterned backgrounds, very small fills and fills obscured by dense text may be missed. The unchanged original-image reference page remains the visual source of truth.


### Independent logo and graphic objects

Image-to-Word export now makes a conservative pass for larger non-text graphic regions. It suppresses OCR line boxes, tables, rules, QR/barcode crops and detected shaded regions before extracting candidate artwork. Accepted regions are inserted as separate floating Word picture objects with page-relative source coordinates, so each can be selected, resized and moved independently in Word. QR and barcode crops use the same anchored placement. This is raster extraction, not vector/logo reconstruction. Small icons, graphics touching text, transparent artwork on white backgrounds and large photographic areas may be missed; the unchanged source reference page is retained.


### Source-versus-canvas comparison

The web editor's **Compare source / current canvas** control opens a side-by-side view of the unchanged uploaded image (or currently selected PDF page) and the current editable canvas. The comparison request explicitly bypasses the HD working-copy enhancement. The comparison helps inspect edits before export. It compares canvas state; it does not claim to render the DOCX file or reproduce Microsoft Word's final pagination.


White-background logo detection groups nearby disconnected colored or dark artwork marks before cropping. The crop retains its original white pixels and is inserted as a separately anchored picture. This improves recovery of logos composed of separated letters or symbols, but is still heuristic and can merge nearby artwork when spacing is small.


Graphic grouping uses a capped morphology kernel on large scans to reduce accidental merging with nearby OCR text. OCR regions remain excluded from graphic crops.

### Borderless text replacement and colour sampling
- Selecting an OCR result and choosing Replace text opens a dedicated edit panel instead of a browser prompt.
- The panel supports replacement or removal, separate text/background colours, and an on-page eyedropper for sampling either colour.
- The old text area can be reconstructed from surrounding pixels or filled with a selected solid colour. Saved OCR edits have no visible selection boundary.
- Direct inline OCR edits also open the same panel before applying the change.

### Advanced background reconstruction modes
- The text-change panel now offers Smart Auto, Smooth Gradient, Complex Texture (Navier–Stokes), Fast Repair (Telea), and Solid Fill.
- Smart Auto measures edge texture around the selected region: smooth areas use directional gradient interpolation, while textured areas use a blended Telea/Navier–Stokes restoration.
- Gradient reconstruction estimates pixels from opposing edges and is intended for smooth gradients and simple ruled backgrounds. Texture restoration is content-dependent and may still need review on repeated patterns, strong perspective, or large removed objects.
- The API reports the selected restoration path in `X-Background-Restoration-Method` and rejects unknown methods.


### HD document working copies and patch-based reconstruction

- Uploading an image or opening a PDF page now creates an enhanced working copy for editing. The uploaded source file remains unchanged; response headers report original and working dimensions plus the processing method.
- The preparation pass uses conservative denoising, local contrast recovery and mild sharpening. Smaller pages are enlarged up to 2× (subject to the 40-megapixel limit); FSRCNN is used only when its model is installed, otherwise Lanczos resampling is used. Upscaling cannot recover details that were absent from the source.
- Smart Auto now routes textured regions to exemplar patch matching. It compares the known border around the removed area with clean source patches in the expanded local search area, then copies the best matching interior patch. If no sufficiently close exemplar exists, it falls back to blended Telea/Navier–Stokes restoration.
- Reconstruction compositing changes only pixels inside the requested mask; pixels outside the selected rectangle remain byte-identical. Patch matching is most effective for repeated paper grain, repeated lines, tiles and other locally repeated textures. Unique patterns and large occlusions may still need manual cleanup.


### Photoshop-style docked workspace

- The editor places the tool palette in a collapsible left dock and document, transform, enhancement, history, export, OCR and selection properties in a collapsible right dock. Both panels can be expanded or collapsed independently.
- The top menu bar groups File, Edit, Image, Select, Text & OCR and View commands. Menu actions trigger the same underlying editor controls, so keyboard shortcuts and existing workflows remain available.
- The Photoshop-style Layers section is integrated into the right Properties dock. It lists the locked source/background image and independent text, graphic/image, shape and table layers, with per-layer visibility, locking, deletion, duplication and stacking-order controls.
- Layer rows include visual thumbnails, drag-and-drop stacking order and collapsible group headers. Group collapse state is saved in `.pfx` projects. The background can be replaced independently from overlay layers; existing layer coordinates and OCR boxes are scaled to the replacement dimensions, and a dedicated Undo background action restores the previous source image.
- Shift-click layer names to multi-select, then use **Group selected** or **Ungroup**. Groups are persisted with editable layer state and exposed to the AI layer context; renaming is available for individual layers. The source/background layer remains fixed and can be hidden or shown independently of overlay objects.

### Automatic document deskew

- Image and PDF-page working copies now estimate small scan tilt from long, near-horizontal line segments.
- Rotation is applied only when at least six line segments agree on a small skew (0.35°–6°) with low angular dispersion. Images without strong document-line evidence retain their original orientation.
- Deskew expands the output canvas instead of cropping page corners. The applied correction is reported in the `X-Deskew-Angle` response header and in the enhancement method.
- Raster image uploads also use conservative four-corner page detection before deskew and HD enhancement. Rectification requires a dominant convex quadrilateral, sufficient page area and clear contrast against its surroundings; uncertain images are left unwarped. `X-Perspective-Correction` and `X-Perspective-Confidence` report the decision. PDF pages are not perspective-warped because they already have page geometry.
- Perspective correction estimates a flat page plane. Use **Image → Adjust page boundary** (or the right Document panel button) to open the original raster image with four draggable corner handles. Apply transforms the untouched upload using the adjusted quadrilateral; Cancel leaves the canvas unchanged, and Undo can revert an applied correction. If automatic detection is uncertain, provisional near-edge corners are provided for manual placement. Curled pages, shadows crossing page edges, low-contrast boundaries, overlapping sheets and backgrounds with strong rectangular objects can still defeat detection; inspect the working copy against the source before editing or export. Manual four-corner correction is raster-image only; PDF pages retain their native page geometry.


### Canvas layer selection and multi-object transforms

- Click an editable object on the canvas to select its corresponding layer; locked layers can also be selected.
- Hold **Shift**, **Ctrl**, or **Command** while clicking objects to toggle them in or out of a multi-selection.
- Drag any selected unlocked object to move the selected unlocked layers together.
- Use the shared selection frame's bottom-right handle to resize the selected layers together while retaining their relative positions. Locked layers remain unchanged.
- Click the page background to clear the canvas selection.


### Layer alignment, distribution and keyboard controls

- Align a multi-selection by left, horizontal center, right, top, vertical center, or bottom edges.
- Distribute three or more selected layers evenly across the horizontal or vertical axis while preserving the outermost bounds. Distribution is refused when the objects cannot fit without overlap.
- Arrow keys nudge selected unlocked layers by 1 canvas pixel; **Shift + Arrow** nudges by 10 pixels.
- **Delete** or **Backspace** removes all selected unlocked layers. Locked layers are retained, and text inputs remain unaffected.


### Marquee selection, snapping and smart alignment guides

- Drag on an empty page area to draw a marquee selection box. Every visible editable object intersecting the box is selected; hold **Shift**, **Ctrl** or **Command** to add the intersecting objects to the current selection.
- While dragging a selected object or group, nearby object edges and centers, plus the canvas edges and center, act as snap targets. Snapping tolerance is approximately 8 screen pixels and is converted to canvas coordinates.
- Temporary cyan dashed vertical and horizontal guides show the active snap alignment. Guides are editor overlays and are not included in exported images or project content.
- Locked visible layers can be selected by marquee but are not moved by group dragging.


### Live spacing measurements and equal-distance snapping

- During object or group dragging, the editor measures the nearest clear horizontal and vertical gaps to neighboring visible objects.
- Measurement labels show the exact gap in canvas pixels (for example, **24 px**); the yellow measurement ticks are temporary overlays.
- When the moving selection is close to equal spacing between two neighboring objects, it snaps to the midpoint where both gaps match and labels them **equal**.
- Equal-spacing snapping uses the same screen-scaled tolerance as alignment snapping. Measurements and guides are not part of the exported document.



### Smart alignment presets with preview
- Select at least two visible, unlocked objects and choose **Preview equal width** or **Preview equal height** to match that dimension to the active selected object.
- **Preview match size** matches both width and height to the active selected object while keeping each object's center as close as possible to its original position.
- **Preview H margins** and **Preview V margins** arrange the selected objects along the chosen axis, preserving their dimensions and using the requested **Outer margin (px)** at both canvas edges. The remaining space is divided into equal gaps.
- Dashed blue outlines show proposed bounds without changing the objects. Choose **Apply preset** to commit all geometry changes as one undoable edit, or **Cancel preset** to discard the preview.
- Preset previews require at least two visible, unlocked selected objects. A preview is rejected if the requested margins leave insufficient room. Only one layout preview mode can be active at a time.


### Canvas alignment presets with preview
- Select at least two visible, unlocked objects and choose **Preview page left**, **Preview page center H**, or **Preview page right** to align their respective horizontal bounds to the canvas.
- Choose **Preview page top**, **Preview page center V**, or **Preview page bottom** to align their vertical bounds to the canvas.
- The presets preserve each object's width and height and move only the selected objects on the chosen axis.
- Dashed blue outlines show the proposed positions without changing the current layout. Choose **Apply preset** to commit the alignment as one undoable edit, or **Cancel preset** to discard it.
- Page alignment is based on the full canvas dimensions, not the visible viewport or the combined selection bounds.


### Responsive object constraints
- Select one or more visible, unlocked objects in Layers and choose **Fixed margins** or **Proportional position**, then select **Set constraints**.
- Fixed margins anchors the constrained group to its nearest horizontal and vertical canvas edges and preserves those margins as the canvas changes size. Proportional position preserves the group's top-left position as a proportion of the canvas dimensions.
- Objects in a constraint group move together, preserving their relative alignment and spacing. Object width and height remain unchanged by default.
- Enable **Scale dimensions too** before setting constraints to scale object dimensions and internal group spacing proportionally with canvas width and height.
- When the canvas width or height changes, PixelForge creates a dashed green responsive-reflow preview. Choose **Apply reflow** to commit the proposed geometry as one undoable layer edit, or **Cancel reflow** to leave object geometry unchanged.
- **Preview reflow** can recalculate the current constraints at the current canvas size. **Clear constraints** removes the selected object's complete constraint group.
- Constraints are stored in layer data and therefore travel with .pfx projects. Hidden and locked objects are excluded from constraint capture and are never moved by reflow.

### Equal-spacing distribution with preview

- Select at least three visible, unlocked objects and choose **Preview H gaps** or **Preview V gaps** in the Layers panel.
- The preview keeps the outermost object positions fixed and calculates one identical gap between every neighboring object, using their actual widths or heights.
- Dashed amber outlines show the proposed object positions without changing the actual layer coordinates. The preview badge reports the calculated gap in canvas pixels.
- Choose **Apply spacing** to commit the preview as one undoable layer edit, or **Cancel preview** to discard it without changing objects.
- If the selection changes or the objects cannot fit without overlap, the preview cannot be applied.
