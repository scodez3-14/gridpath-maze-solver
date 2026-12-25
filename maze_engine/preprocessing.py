"""Image preprocessing module: decode, resize, grayscale, threshold, and auto-crop."""

from __future__ import annotations

from dataclasses import dataclass
import cv2
import numpy as np


@dataclass
class PreprocessResult:
    original_bgr: np.ndarray
    working_bgr: np.ndarray
    grayscale: np.ndarray
    binary_full: np.ndarray       # 0 (wall) or 255 (path) at working resolution
    binary_cropped: np.ndarray    # 0 (wall) or 255 (path) cropped tight to maze walls
    crop_box: tuple[int, int, int, int]  # (top, left, bottom, right) in working coords
    scale: float                  # working_dim / original_dim
    threshold_value: float
    inverted: bool


def preprocess_maze_image(
    image_bgr: np.ndarray,
    max_dimension: int = 560,
    invert_colors: bool = False,
    auto_crop: bool = True,
) -> PreprocessResult:
    """Convert raw BGR image into a clean, cropped binary mask (0=wall, 255=path)."""
    if image_bgr is None or image_bgr.size == 0:
        raise ValueError("Input image is empty or unreadable.")

    orig_h, orig_w = image_bgr.shape[:2]
    max_side = max(orig_h, orig_w)
    scale = 1.0

    if max_side > max_dimension:
        scale = max_dimension / float(max_side)
        new_w = max(32, int(round(orig_w * scale)))
        new_h = max(32, int(round(orig_h * scale)))
        working_bgr = cv2.resize(image_bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)
    else:
        working_bgr = image_bgr.copy()

    gray = cv2.cvtColor(working_bgr, cv2.COLOR_BGR2GRAY)

    # Light Gaussian blur removes single-pixel JPEG speckles without erasing walls
    if min(gray.shape[:2]) >= 120:
        blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    else:
        blurred = gray

    thresh_mode = cv2.THRESH_BINARY_INV if invert_colors else cv2.THRESH_BINARY
    thresh_val, binary_full = cv2.threshold(
        blurred, 0, 255, thresh_mode + cv2.THRESH_OTSU
    )

    # Remove tiny isolated wall specks (noise) while keeping real walls intact
    wall_mask = (binary_full == 0).astype(np.uint8)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(wall_mask, connectivity=8)
    if num_labels > 2:
        min_component_area = max(6, int(0.00015 * wall_mask.size))
        cleaned_walls = np.zeros_like(wall_mask)
        for label_idx in range(1, num_labels):
            if stats[label_idx, cv2.CC_STAT_AREA] >= min_component_area:
                cleaned_walls[labels == label_idx] = 1
        if np.any(cleaned_walls):
            binary_full = np.where(cleaned_walls == 1, 0, 255).astype(np.uint8)

    h, w = binary_full.shape
    top, left, bottom, right = 0, 0, h, w

    if auto_crop:
        wall_rows, wall_cols = np.where(binary_full == 0)
        if wall_rows.size > 0 and wall_cols.size > 0:
            top = int(wall_rows.min())
            bottom = int(wall_rows.max()) + 1
            left = int(wall_cols.min())
            right = int(wall_cols.max()) + 1

    binary_cropped = binary_full[top:bottom, left:right].copy()

    return PreprocessResult(
        original_bgr=image_bgr,
        working_bgr=working_bgr,
        grayscale=gray,
        binary_full=binary_full,
        binary_cropped=binary_cropped,
        crop_box=(top, left, bottom, right),
        scale=scale,
        threshold_value=float(thresh_val),
        inverted=invert_colors,
    )
