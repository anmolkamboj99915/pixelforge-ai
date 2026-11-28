from pathlib import Path
from typing import Mapping

import fitz


def export_pdf_with_overrides(source_path, output_path, page_overrides: Mapping[int, bytes], scale=2.0):
    """Export every source PDF page, replacing edited pages with PNG snapshots.

    Original page dimensions are retained. Pages are rasterized in the output,
    so this preserves visual appearance rather than selectable source text.
    """
    if scale <= 0:
        raise ValueError("Render scale must be greater than zero.")

    source_path = Path(source_path)
    output_path = Path(output_path)
    if source_path.resolve() == output_path.resolve():
        raise ValueError("Choose a different output path so the source PDF is not overwritten.")

    with fitz.open(str(source_path)) as source:
        if source.is_encrypted and not source.authenticate(""):
            raise RuntimeError("The source PDF is password-protected.")
        output = fitz.open()
        try:
            for page_index, source_page in enumerate(source):
                if page_index in page_overrides:
                    image_bytes = page_overrides[page_index]
                    if not image_bytes:
                        raise ValueError(f"Edited page {page_index + 1} contains no image data.")
                else:
                    pixmap = source_page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                    image_bytes = pixmap.tobytes("png")

                page_rect = source_page.rect
                output_page = output.new_page(width=page_rect.width, height=page_rect.height)
                output_page.insert_image(output_page.rect, stream=image_bytes, keep_proportion=False)

            output.save(str(output_path), garbage=4, deflate=True)
        finally:
            output.close()
