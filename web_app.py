from __future__ import annotations
import base64, io, json, os, tempfile
from pathlib import Path
import fitz, cv2, numpy as np, pytesseract
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from pixelforge.ocr_tools import extract_ocr_results

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"
MAX_UPLOAD = 25 * 1024 * 1024
MAX_PIXELS = 40_000_000
ALLOWED_IMAGES = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
app = FastAPI(title="PixelForge Studio Web", version="1.0.0")
app.mount("/assets", StaticFiles(directory=str(WEB_DIR)), name="assets")

@app.head("/")
async def home_head():
    return Response(status_code=200)

@app.get("/")
async def home():
    return FileResponse(WEB_DIR / "index.html")

@app.get("/api/health")
async def health():
    try:
        ocr_ready = bool(pytesseract.get_tesseract_version())
    except Exception:
        ocr_ready = False
    return {"status":"ok","app":"PixelForge Studio","version":app.version,"ocr":ocr_ready}

async def read_upload(file: UploadFile) -> bytes:
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File exceeds the 25 MB upload limit.")
    if not data:
        raise HTTPException(400, "The uploaded file is empty.")
    return data

def image_from_bytes(data: bytes) -> Image.Image:
    try:
        image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
        if image.width * image.height > MAX_PIXELS:
            raise HTTPException(413, "Image dimensions exceed the 40 megapixel limit.")
        return image
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(400, "Unsupported or invalid image file.") from exc

def png_response(image: Image.Image, headers=None) -> Response:
    buffer=io.BytesIO()
    image.save(buffer, format="PNG")
    return Response(buffer.getvalue(), media_type="image/png", headers=headers or {})

@app.post("/api/open")
async def open_document(file: UploadFile = File(...)):
    data=await read_upload(file)
    suffix=Path(file.filename or "").suffix.lower()
    if suffix==".pdf" or data[:5]==b"%PDF-":
        try:
            with fitz.open(stream=data, filetype="pdf") as doc:
                if doc.is_encrypted and not doc.authenticate(""):
                    raise HTTPException(400,"Password-protected PDFs are not supported.")
                if not len(doc): raise HTTPException(400,"The PDF has no pages.")
                if len(doc)>100: raise HTTPException(413,"PDFs are limited to 100 pages.")
                page=doc[0]; pix=page.get_pixmap(matrix=fitz.Matrix(1.7,1.7),alpha=False)
                image=Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
                if image.width*image.height>MAX_PIXELS: raise HTTPException(413,"Rendered PDF page exceeds 40 megapixels.")
                return png_response(image,{"X-Document-Type":"pdf","X-Page-Count":str(len(doc)),"X-Page-Width":str(page.rect.width),"X-Page-Height":str(page.rect.height),"X-Page-Index":"0"})
        except HTTPException: raise
        except Exception as exc: raise HTTPException(400,"Could not read this PDF.") from exc
    if suffix not in ALLOWED_IMAGES: raise HTTPException(415,"Use PNG, JPG, BMP, TIFF, WEBP or PDF.")
    image=image_from_bytes(data)
    return png_response(image,{"X-Document-Type":"image","X-Page-Count":"1","X-Page-Width":str(image.width),"X-Page-Height":str(image.height),"X-Page-Index":"0"})

@app.post("/api/pdf/page")
async def render_pdf_page(file: UploadFile=File(...), page_index: int=Form(...)):
    data=await read_upload(file)
    try:
        with fitz.open(stream=data,filetype="pdf") as doc:
            if doc.is_encrypted and not doc.authenticate(""): raise HTTPException(400,"Password-protected PDFs are not supported.")
            if len(doc)>100: raise HTTPException(413,"PDFs are limited to 100 pages.")
            if page_index<0 or page_index>=len(doc): raise HTTPException(400,"PDF page number is out of range.")
            page=doc[page_index]; pix=page.get_pixmap(matrix=fitz.Matrix(1.7,1.7),alpha=False)
            image=Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
            if image.width*image.height>MAX_PIXELS: raise HTTPException(413,"Rendered PDF page exceeds 40 megapixels.")
            return png_response(image,{"X-Document-Type":"pdf","X-Page-Count":str(len(doc)),"X-Page-Width":str(page.rect.width),"X-Page-Height":str(page.rect.height),"X-Page-Index":str(page_index)})
    except HTTPException: raise
    except Exception as exc: raise HTTPException(400,"Could not render the requested PDF page.") from exc

@app.post("/api/ocr")
async def run_ocr(file: UploadFile=File(...), min_confidence: int=Form(35), lang: str=Form('eng+hin')):
    data=await read_upload(file)
    if not 0<=min_confidence<=100: raise HTTPException(400,"Confidence must be between 0 and 100.")
    if lang not in {"eng", "hin", "eng+hin"}: raise HTTPException(400,"Supported OCR languages are eng, hin and eng+hin.")
    image=image_from_bytes(data); fd,path=tempfile.mkstemp(suffix=".png")
    try:
        with os.fdopen(fd,"wb") as target: image.save(target,format="PNG")
        results=extract_ocr_results(path,min_confidence=min_confidence,lang=lang)
        return {"results":results,"count":len(results)}
    except Exception as exc: raise HTTPException(500,f"OCR failed: {exc}") from exc
    finally:
        try: os.unlink(path)
        except OSError: pass

@app.post("/api/inpaint")
async def inpaint_region(file: UploadFile=File(...), x:int=Form(...), y:int=Form(...), width:int=Form(...), height:int=Form(...), padding:int=Form(3), radius:float=Form(3.0)):
    data=await read_upload(file); image=image_from_bytes(data)
    if width<=0 or height<=0 or radius<=0 or radius>20: raise HTTPException(400,"Invalid OCR region or inpainting radius.")
    if x<0 or y<0 or x+width>image.width or y+height>image.height: raise HTTPException(400,"OCR region is outside the image.")
    rgb=np.asarray(image); pad=max(0,min(padding,30))
    left,top=max(0,x-pad),max(0,y-pad); right,bottom=min(image.width,x+width+pad),min(image.height,y+height+pad)
    crop=rgb[top:bottom,left:right].copy(); mask=np.zeros(crop.shape[:2],dtype=np.uint8)
    mask[y-top:y+height-top,x-left:x+width-left]=255
    restored=cv2.inpaint(cv2.cvtColor(crop,cv2.COLOR_RGB2BGR),mask,float(radius),cv2.INPAINT_TELEA)
    output=rgb.copy(); output[top:bottom,left:right]=cv2.cvtColor(restored,cv2.COLOR_BGR2RGB)
    return png_response(Image.fromarray(output))

@app.post("/api/enhance")
async def enhance_image(file: UploadFile = File(...), mode: str = Form("auto"), scale: int = Form(2), strength: int = Form(60)):
    """Classical photo enhancement; does not invent missing image detail."""
    data = await read_upload(file)
    image = image_from_bytes(data)
    if mode not in {"auto", "sharpen", "denoise", "lowlight", "upscale", "deblur"}:
        raise HTTPException(400, "Unsupported enhancement mode.")
    if scale not in {2, 4}:
        raise HTTPException(400, "Upscale factor must be 2 or 4.")
    if not 0 <= strength <= 100:
        raise HTTPException(400, "Enhancement strength must be between 0 and 100.")
    amount = strength / 100.0
    bgr = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
    if mode in {"auto", "denoise"}:
        h = 3 + int(amount * 5)
        bgr = cv2.fastNlMeansDenoisingColored(bgr, None, h, h, 7, 21)
    if mode in {"auto", "lowlight"}:
        lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        l = cv2.createCLAHE(clipLimit=1.5 + amount * 1.5, tileGridSize=(8, 8)).apply(l)
        bgr = cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR)
        if mode == "lowlight":
            lut = np.array([min(255, round(((i / 255.0) ** 0.72) * 255)) for i in range(256)], dtype=np.uint8)
            bgr = cv2.LUT(bgr, lut)
    if mode == "deblur":
        # Richardson-Lucy deconvolution on luminance; conservative blend limits ringing.
        lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
        luminance, chroma_a, chroma_b = cv2.split(lab)
        source = luminance.astype(np.float32) / 255.0
        sigma = 0.85 + amount * 0.65
        coords = np.arange(-2, 3, dtype=np.float32)
        xx, yy = np.meshgrid(coords, coords)
        psf = np.exp(-(xx * xx + yy * yy) / (2.0 * sigma * sigma))
        psf /= psf.sum()
        estimate = np.maximum(source.copy(), 1e-4)
        for _ in range(4 + int(amount * 5)):
            blurred_estimate = cv2.filter2D(estimate, -1, psf, borderType=cv2.BORDER_REFLECT)
            ratio = source / np.maximum(blurred_estimate, 1e-4)
            correction = cv2.filter2D(ratio, -1, psf[::-1, ::-1], borderType=cv2.BORDER_REFLECT)
            estimate *= np.maximum(correction, 1e-4)
        restored = np.clip(estimate, 0.0, 1.0)
        blend = 0.35 + amount * 0.45
        luminance = np.clip((source * (1.0 - blend) + restored * blend) * 255.0, 0, 255).astype(np.uint8)
        bgr = cv2.cvtColor(cv2.merge((luminance, chroma_a, chroma_b)), cv2.COLOR_LAB2BGR)
    if mode in {"auto", "sharpen"}:
        blurred = cv2.GaussianBlur(bgr, (0, 0), 1.15)
        factor = (0.65 if mode == "auto" else 0.9) + amount * 1.1
        bgr = cv2.addWeighted(bgr, 1.0 + factor, blurred, -factor, 0)
    output = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    if mode == "upscale":
        new_size = (output.width * scale, output.height * scale)
        if new_size[0] * new_size[1] > MAX_PIXELS:
            raise HTTPException(413, "Upscaled image would exceed the 40 megapixel output limit.")
        output = output.resize(new_size, Image.Resampling.LANCZOS)
    return png_response(output, {"X-Enhancement-Mode": mode, "X-Enhancement-Method": "opencv-classical", "X-Enhancement-Note": "non-generative restoration"})


@app.post("/api/export/pdf")
async def export_pdf(file:UploadFile=File(...), edited_pages:str=Form(...)):
    source=await read_upload(file)
    try:
        edits=json.loads(edited_pages)
        if not isinstance(edits,dict) or len(edits)>100: raise ValueError("Expected at most 100 edited page images.")
        output=fitz.open()
        try:
            if source[:5] == b"%PDF-":
                original=fitz.open(stream=source,filetype="pdf")
                try:
                    if original.is_encrypted and not original.authenticate(""): raise HTTPException(400,"Password-protected PDFs are not supported.")
                    if len(original)>100: raise HTTPException(413,"PDFs are limited to 100 pages.")
                    for index,page in enumerate(original):
                        encoded=edits.get(str(index))
                        if encoded:
                            if "," in encoded: encoded=encoded.split(",",1)[1]
                            image_bytes=base64.b64decode(encoded,validate=True)
                            if len(image_bytes)>MAX_UPLOAD: raise HTTPException(413,"An edited page image is too large.")
                        else:
                            pix=page.get_pixmap(matrix=fitz.Matrix(1.7,1.7),alpha=False); image_bytes=pix.tobytes("png")
                        new_page=output.new_page(width=page.rect.width,height=page.rect.height)
                        new_page.insert_image(new_page.rect,stream=image_bytes,keep_proportion=False)
                finally: original.close()
            else:
                image=image_from_bytes(source)
                encoded=edits.get("0")
                if encoded:
                    if "," in encoded: encoded=encoded.split(",",1)[1]
                    image_bytes=base64.b64decode(encoded,validate=True)
                else:
                    buffer=io.BytesIO(); image.save(buffer,format="PNG"); image_bytes=buffer.getvalue()
                new_page=output.new_page(width=image.width*0.75,height=image.height*0.75)
                new_page.insert_image(new_page.rect,stream=image_bytes,keep_proportion=False)
            buffer=io.BytesIO(); output.save(buffer,garbage=4,deflate=True)
            return Response(buffer.getvalue(),media_type="application/pdf",headers={"Content-Disposition":'attachment; filename="pixelforge-edited.pdf"'})
        finally: output.close()
    except HTTPException: raise
    except Exception as exc: raise HTTPException(400,f"PDF export failed: {exc}") from exc

@app.get("/api/info")
async def info():
    return {"features":["image-and-pdf","canvas-annotations","crop","rotate","flip","text-overlay","ocr-word-line-paragraph","opencv-inpainting","undo-redo","png-jpeg-export","multi-page-pdf-export"],"limits":{"upload_mb":25,"image_megapixels":40,"pdf_pages":100}}
