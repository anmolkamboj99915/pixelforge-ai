"""Coordinate-to-Word geometry helpers for image-based document reconstruction.

Coordinates are measured in source-image pixels. Returned dimensions are Word points,
using one uniform scale so horizontal and vertical positions remain proportional.
"""
from __future__ import annotations


def calculate_page_geometry(
    image_width: int,
    image_height: int,
    *,
    max_page_width_inches: float = 11.69,
    max_page_height_inches: float = 16.54,
    margin_inches: float = 0.45,
) -> dict[str, float]:
    if image_width <= 0 or image_height <= 0:
        raise ValueError("Image dimensions must be positive.")
    if margin_inches < 0 or max_page_width_inches <= 2 * margin_inches or max_page_height_inches <= 2 * margin_inches:
        raise ValueError("Page dimensions and margins are invalid.")

    page_width = max_page_width_inches
    page_height = page_width * image_height / image_width
    if page_height > max_page_height_inches:
        page_height = max_page_height_inches
        page_width = page_height * image_width / image_height

    usable_width = page_width - 2 * margin_inches
    usable_height = page_height - 2 * margin_inches
    scale_points_per_pixel = min(
        usable_width * 72 / image_width,
        usable_height * 72 / image_height,
    )
    return {
        "page_width_inches": page_width,
        "page_height_inches": page_height,
        "margin_inches": margin_inches,
        "scale_points_per_pixel": scale_points_per_pixel,
        "content_width_points": image_width * scale_points_per_pixel,
        "content_height_points": image_height * scale_points_per_pixel,
    }


def pixel_box_to_word_points(
    bbox: list[float] | tuple[float, float, float, float],
    image_width: int,
    scale_points_per_pixel: float,
) -> dict[str, float]:
    if len(bbox) != 4:
        raise ValueError("A bounding box must contain x, y, width and height.")
    x, y, width, height = (float(value) for value in bbox)
    if min(x, y, width, height) < 0 or width == 0 or height == 0:
        raise ValueError("Bounding-box coordinates must be non-negative with positive size.")
    if x + width > image_width:
        raise ValueError("Bounding box extends beyond the source image width.")
    scale = float(scale_points_per_pixel)
    if scale <= 0:
        raise ValueError("Scale must be positive.")
    return {
        "left_points": x * scale,
        "top_points": y * scale,
        "width_points": width * scale,
        "height_points": height * scale,
        "right_points": max(0.0, (image_width - x - width) * scale),
    }
