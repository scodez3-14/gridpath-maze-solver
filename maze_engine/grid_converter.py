"""Binary grid conversion module: turn thresholded maze into a 0/1 NumPy array."""

from __future__ import annotations

from dataclasses import dataclass
import cv2
import numpy as np


@dataclass
class GridResult:
    grid: np.ndarray             # uint8 2D array: 0 = wall, 1 = walkable path
    distance_map: np.ndarray     # float32 distance from each walkable pixel to nearest wall
    wall_pixels: int
    path_pixels: int


def convert_to_binary_grid(binary_image: np.ndarray) -> GridResult:
    """Convert a 0/255 OpenCV binary image into a 0/1 NumPy grid plus wall-clearance map."""
    if binary_image.ndim != 2:
        raise ValueError("Expected a 2D grayscale or binary array.")

    grid = (binary_image > 0).astype(np.uint8)

    # Distance transform measures how many pixels each walkable cell sits away from a wall.
    # Used by Dijkstra when center-hugging corridor paths are enabled.
    distance_map = cv2.distanceTransform(grid, cv2.DIST_L2, 5).astype(np.float32)

    path_pixels = int(np.count_nonzero(grid))
    wall_pixels = int(grid.size - path_pixels)

    return GridResult(
        grid=grid,
        distance_map=distance_map,
        wall_pixels=wall_pixels,
        path_pixels=path_pixels,
    )
