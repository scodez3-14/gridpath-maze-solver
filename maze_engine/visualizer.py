"""Solution visualization module: overlay shortest path onto original image."""

from __future__ import annotations

import base64
import cv2
import numpy as np


def encode_png_data_url(image_bgr: np.ndarray) -> str:
    """Encode an OpenCV BGR or grayscale image into a PNG data URL."""
    ok, buf = cv2.imencode(".png", image_bgr)
    if not ok:
        raise RuntimeError("Failed to encode PNG image.")
    b64 = base64.b64encode(buf.tobytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def render_binary_preview(binary_cropped: np.ndarray) -> np.ndarray:
    """Render the binary 0/1 grid as a crisp dark-surface preview image."""
    h, w = binary_cropped.shape
    canvas = np.zeros((h, w, 3), dtype=np.uint8)
    # Walls = deep obsidian (#181818), Walkable path = crisp light gray (#E5E5E5)
    canvas[binary_cropped == 0] = (24, 24, 24)
    canvas[binary_cropped > 0] = (232, 232, 232)
    return canvas


def map_grid_to_original(
    points_rc: list[tuple[int, int]],
    crop_box: tuple[int, int, int, int],
    scale: float,
    orig_shape: tuple[int, int],
) -> list[tuple[int, int]]:
    """Map (row, col) coordinates in cropped working grid back to (x, y) on original image."""
    top, left, _, _ = crop_box
    orig_h, orig_w = orig_shape
    inv_scale = 1.0 / scale if scale > 0 else 1.0
    mapped: list[tuple[int, int]] = []
    for r, c in points_rc:
        x = int(np.clip(round((c + left) * inv_scale), 0, orig_w - 1))
        y = int(np.clip(round((r + top) * inv_scale), 0, orig_h - 1))
        mapped.append((x, y))
    return mapped


def render_solution_overlay(
    original_bgr: np.ndarray,
    path_xy: list[tuple[int, int]],
    start_xy: tuple[int, int],
    end_xy: tuple[int, int],
) -> np.ndarray:
    """Overlay the solved shortest path and start/end markers onto the original color image."""
    overlay = original_bgr.copy()
    h, w = overlay.shape[:2]
    thickness = max(2, int(round(min(h, w) / 90)))
    marker_r = max(5, int(round(min(h, w) / 48)))

    if len(path_xy) >= 2:
        pts = np.array(path_xy, dtype=np.int32).reshape((-1, 1, 2))
        # Subtle outer halo for crisp legibility on both light and dark mazes
        cv2.polylines(overlay, [pts], isClosed=False, color=(15, 23, 18), thickness=thickness + 2, lineType=cv2.LINE_AA)
        # Emerald green path line (BGR)
        cv2.polylines(overlay, [pts], isClosed=False, color=(129, 185, 16), thickness=thickness, lineType=cv2.LINE_AA)

    # Start marker (Emerald)
    cv2.circle(overlay, start_xy, marker_r + 2, (24, 24, 24), -1, lineType=cv2.LINE_AA)
    cv2.circle(overlay, start_xy, marker_r, (129, 185, 16), -1, lineType=cv2.LINE_AA)

    # End marker (Amber)
    cv2.circle(overlay, end_xy, marker_r + 2, (24, 24, 24), -1, lineType=cv2.LINE_AA)
    cv2.circle(overlay, end_xy, marker_r, (36, 191, 251), -1, lineType=cv2.LINE_AA)

    return overlay
