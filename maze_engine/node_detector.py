"""Start and end node detection module: border openings, color markers, or manual picks."""

from __future__ import annotations

from dataclasses import dataclass
import cv2
import numpy as np


@dataclass
class NodeDetectionResult:
    start: tuple[int, int]  # (row, col) inside cropped grid
    end: tuple[int, int]    # (row, col) inside cropped grid
    method: str             # "border_openings" | "color_markers" | "manual" | "fallback_corners"


def _snap_to_nearest_walkable(grid: np.ndarray, row: int, col: int) -> tuple[int, int]:
    """Ensure a coordinate lies on a walkable (1) cell, snapping to nearest walkable if needed."""
    h, w = grid.shape
    row = int(np.clip(row, 0, h - 1))
    col = int(np.clip(col, 0, w - 1))
    if grid[row, col] == 1:
        return (row, col)

    walkable_r, walkable_c = np.where(grid == 1)
    if walkable_r.size == 0:
        raise ValueError("The maze image contains no walkable path pixels.")

    dists = (walkable_r - row) ** 2 + (walkable_c - col) ** 2
    idx = int(np.argmin(dists))
    return (int(walkable_r[idx]), int(walkable_c[idx]))


def _find_contiguous_runs(indices: np.ndarray, min_len: int = 2) -> list[tuple[int, int]]:
    """Group sorted 1D indices into (start, end) contiguous segments."""
    if indices.size == 0:
        return []
    runs: list[tuple[int, int]] = []
    start = int(indices[0])
    prev = start
    for val in indices[1:]:
        v = int(val)
        if v == prev + 1:
            prev = v
        else:
            if prev - start + 1 >= min_len:
                runs.append((start, prev))
            start = prev = v
    if prev - start + 1 >= min_len:
        runs.append((start, prev))
    return runs


def _detect_color_markers(cropped_bgr: np.ndarray, grid: np.ndarray) -> tuple[tuple[int, int], tuple[int, int]] | None:
    """Detect optional green (start) and red (end) painted markers on the maze."""
    hsv = cv2.cvtColor(cropped_bgr, cv2.COLOR_BGR2HSV)

    # Green mask
    green = cv2.inRange(hsv, np.array([38, 90, 60]), np.array([88, 255, 255]))
    # Red mask (wraps around 0/180 in HSV)
    red1 = cv2.inRange(hsv, np.array([0, 100, 60]), np.array([12, 255, 255]))
    red2 = cv2.inRange(hsv, np.array([168, 100, 60]), np.array([180, 255, 255]))
    red = cv2.bitwise_or(red1, red2)

    g_r, g_c = np.where(green > 0)
    r_r, r_c = np.where(red > 0)

    if g_r.size >= 12 and r_r.size >= 12:
        start = _snap_to_nearest_walkable(grid, int(np.mean(g_r)), int(np.mean(g_c)))
        end = _snap_to_nearest_walkable(grid, int(np.mean(r_r)), int(np.mean(r_c)))
        if start != end:
            return start, end
    return None


def _detect_border_openings(grid: np.ndarray) -> list[tuple[int, int]]:
    """Scan all four outer edges of the cropped maze for openings in the perimeter wall."""
    h, w = grid.shape
    depth = max(1, min(4, min(h, w) // 25))
    candidates: list[tuple[int, int]] = []

    # Top edge: pixels that are walkable across the top strip
    top_strip = np.all(grid[0:depth, :] == 1, axis=0)
    for a, b in _find_contiguous_runs(np.where(top_strip)[0], min_len=2):
        # Skip huge full-edge openings (e.g., circular maze outer corners)
        if (b - a + 1) < w * 0.4:
            candidates.append((0, (a + b) // 2))

    # Bottom edge
    bot_strip = np.all(grid[h - depth : h, :] == 1, axis=0)
    for a, b in _find_contiguous_runs(np.where(bot_strip)[0], min_len=2):
        if (b - a + 1) < w * 0.4:
            candidates.append((h - 1, (a + b) // 2))

    # Left edge
    left_strip = np.all(grid[:, 0:depth] == 1, axis=1)
    for a, b in _find_contiguous_runs(np.where(left_strip)[0], min_len=2):
        if (b - a + 1) < h * 0.4:
            candidates.append(((a + b) // 2, 0))

    # Right edge
    right_strip = np.all(grid[:, w - depth : w] == 1, axis=1)
    for a, b in _find_contiguous_runs(np.where(right_strip)[0], min_len=2):
        if (b - a + 1) < h * 0.4:
            candidates.append(((a + b) // 2, w - 1))

    # Deduplicate nearby openings (e.g. an opening touching a corner)
    deduped: list[tuple[int, int]] = []
    min_sep_sq = max(25, (min(h, w) // 12) ** 2)
    for pt in candidates:
        if all((pt[0] - q[0]) ** 2 + (pt[1] - q[1]) ** 2 > min_sep_sq for q in deduped):
            deduped.append(pt)
    return deduped


def _is_circular_like(grid: np.ndarray) -> bool:
    """Detect circular/non-rectangular mazes where all four corners are open whitespace."""
    h, w = grid.shape
    pad = max(2, min(h, w) // 20)
    corners = [
        grid[:pad, :pad],
        grid[:pad, w - pad :],
        grid[h - pad :, :pad],
        grid[h - pad :, w - pad :],
    ]
    return all(np.mean(c) > 0.92 for c in corners)


def detect_start_end_nodes(
    grid: np.ndarray,
    cropped_bgr: np.ndarray | None = None,
    manual_start: tuple[int, int] | None = None,
    manual_end: tuple[int, int] | None = None,
) -> NodeDetectionResult:
    """Find start and end coordinates inside the cropped binary grid."""
    h, w = grid.shape

    if manual_start is not None and manual_end is not None:
        s = _snap_to_nearest_walkable(grid, manual_start[0], manual_start[1])
        e = _snap_to_nearest_walkable(grid, manual_end[0], manual_end[1])
        return NodeDetectionResult(start=s, end=e, method="manual")

    if cropped_bgr is not None:
        colored = _detect_color_markers(cropped_bgr, grid)
        if colored is not None:
            return NodeDetectionResult(start=colored[0], end=colored[1], method="color_markers")

    # Circular mazes typically start at the outer top entrance and end at the center
    if _is_circular_like(grid):
        center = _snap_to_nearest_walkable(grid, h // 2, w // 2)
        # Look for an open corridor just inside the top arc of the outer ring
        outer_top = _snap_to_nearest_walkable(grid, max(4, h // 18), min(w - 2, w // 2 + w // 14))
        return NodeDetectionResult(start=outer_top, end=center, method="border_openings")

    openings = _detect_border_openings(grid)
    if len(openings) >= 2:
        # Pick the two openings that are farthest apart, ordering top-left first as start
        best_pair = (openings[0], openings[1])
        best_dist = -1
        for i in range(len(openings)):
            for j in range(i + 1, len(openings)):
                d = (openings[i][0] - openings[j][0]) ** 2 + (openings[i][1] - openings[j][1]) ** 2
                if d > best_dist:
                    best_dist = d
                    best_pair = (openings[i], openings[j])

        p1, p2 = best_pair
        if (p1[0] + p1[1]) <= (p2[0] + p2[1]):
            start, end = p1, p2
        else:
            start, end = p2, p1

        return NodeDetectionResult(
            start=_snap_to_nearest_walkable(grid, *start),
            end=_snap_to_nearest_walkable(grid, *end),
            method="border_openings",
        )

    # Fallback: top-left walkable interior pixel to bottom-right walkable interior pixel
    start = _snap_to_nearest_walkable(grid, max(1, h // 16), max(1, w // 16))
    end = _snap_to_nearest_walkable(grid, min(h - 2, h - h // 16), min(w - 2, w - w // 16))
    return NodeDetectionResult(start=start, end=end, method="fallback_corners")
