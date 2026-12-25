"""Generate clean built-in demo maze PNGs (classic, dense, and circular)."""

from __future__ import annotations

import math
import os
import random
import cv2
import numpy as np


def _generate_rect_maze(
    cols: int,
    rows: int,
    cell_size: int,
    wall_thickness: int,
    margin: int,
    seed: int,
) -> np.ndarray:
    rng = random.Random(seed)
    visited = [[False] * cols for _ in range(rows)]
    passages: set[tuple[tuple[int, int], tuple[int, int]]] = set()

    # Iterative DFS to avoid recursion limit on larger mazes
    stack = [(0, 0)]
    visited[0][0] = True
    while stack:
        r, c = stack[-1]
        dirs = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        rng.shuffle(dirs)
        carved = False
        for dr, dc in dirs:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and not visited[nr][nc]:
                visited[nr][nc] = True
                passages.add(((r, c), (nr, nc)))
                passages.add(((nr, nc), (r, c)))
                stack.append((nr, nc))
                carved = True
                break
        if not carved:
            stack.pop()

    maze_w = cols * cell_size + wall_thickness
    maze_h = rows * cell_size + wall_thickness
    img = np.full((maze_h + 2 * margin, maze_w + 2 * margin, 3), 255, dtype=np.uint8)
    wall_color = (18, 18, 18)

    for r in range(rows):
        for c in range(cols):
            x1 = margin + c * cell_size
            y1 = margin + r * cell_size
            x2 = x1 + cell_size
            y2 = y1 + cell_size

            if not (r == 0 and c == 0) and ((r, c), (r - 1, c)) not in passages:
                cv2.rectangle(img, (x1, y1), (x2 + wall_thickness - 1, y1 + wall_thickness - 1), wall_color, -1)

            if ((r, c), (r, c - 1)) not in passages:
                cv2.rectangle(img, (x1, y1), (x1 + wall_thickness - 1, y2 + wall_thickness - 1), wall_color, -1)

            if r == rows - 1 and c != cols - 1:
                cv2.rectangle(img, (x1, y2), (x2 + wall_thickness - 1, y2 + wall_thickness - 1), wall_color, -1)

            if c == cols - 1:
                cv2.rectangle(img, (x2, y1), (x2 + wall_thickness - 1, y2 + wall_thickness - 1), wall_color, -1)

    return img


def _generate_circular_maze(size: int = 440, rings: int = 6, sectors: int = 12, seed: int = 17) -> np.ndarray:
    """Generate a guaranteed-solvable concentric circular maze PNG."""
    rng = random.Random(seed)
    img = np.full((size, size, 3), 255, dtype=np.uint8)
    cx, cy = size // 2, size // 2
    inner_r = 34
    ring_step = (size // 2 - 28 - inner_r) // rings
    wall_color = (18, 18, 18)
    thickness = 4

    # Build spanning tree over (ring, sector) cells, ring 0 = innermost, rings-1 = outermost
    visited = [[False] * sectors for _ in range(rings)]
    passages: set[tuple[tuple[int, int], tuple[int, int]]] = set()
    stack = [(0, 0)]
    visited[0][0] = True

    while stack:
        ri, se = stack[-1]
        nbrs = [
            (ri, (se - 1) % sectors),
            (ri, (se + 1) % sectors),
        ]
        if ri > 0:
            nbrs.append((ri - 1, se))
        if ri < rings - 1:
            nbrs.append((ri + 1, se))
        rng.shuffle(nbrs)
        carved = False
        for nri, nse in nbrs:
            if not visited[nri][nse]:
                visited[nri][nse] = True
                passages.add(((ri, se), (nri, nse)))
                passages.add(((nri, nse), (ri, se)))
                stack.append((nri, nse))
                carved = True
                break
        if not carved:
            stack.pop()

    deg_step = 360.0 / sectors

    # Draw inner center ring with one entrance into cell (0, 0)
    for se in range(sectors):
        if se == 0:
            continue
        a1 = se * deg_step - 90.0
        a2 = (se + 1) * deg_step - 90.0
        cv2.ellipse(img, (cx, cy), (inner_r, inner_r), 0, a1, a2, wall_color, thickness, cv2.LINE_AA)

    # Draw ring arcs and radial spoke walls
    for ri in range(rings):
        r_in = inner_r + ri * ring_step
        r_out = inner_r + (ri + 1) * ring_step
        for se in range(sectors):
            a1 = se * deg_step - 90.0
            a2 = (se + 1) * deg_step - 90.0

            # Outer arc of this ring (open top entrance on outermost ring at sector 0)
            is_outer_entrance = (ri == rings - 1 and se == 0)
            if not is_outer_entrance and ((ri, se), (ri + 1, se)) not in passages:
                cv2.ellipse(img, (cx, cy), (r_out, r_out), 0, a1, a2, wall_color, thickness, cv2.LINE_AA)

            # Radial spoke wall between sector se and (se - 1)
            prev_se = (se - 1) % sectors
            if ((ri, se), (ri, prev_se)) not in passages:
                rad = math.radians(a1)
                x1 = int(round(cx + r_in * math.cos(rad)))
                y1 = int(round(cy + r_in * math.sin(rad)))
                x2 = int(round(cx + r_out * math.cos(rad)))
                y2 = int(round(cy + r_out * math.sin(rad)))
                cv2.line(img, (x1, y1), (x2, y2), wall_color, thickness, cv2.LINE_AA)

    return img


SAMPLES_METADATA = [
    {
        "id": "classic",
        "name": "Classic grid maze",
        "description": "Clean rectangular 10 by 10 corridor layout with white outer margin",
        "filename": "classic_10x10.png",
    },
    {
        "id": "dense",
        "name": "Dense 18 by 18 maze",
        "description": "Tighter passages with longer dead ends and deeper branching",
        "filename": "dense_18x18.png",
    },
    {
        "id": "circular",
        "name": "Circular ring maze",
        "description": "Concentric curved corridors solved directly at pixel level",
        "filename": "circular_maze.png",
    },
]


def ensure_sample_mazes(samples_dir: str) -> list[dict]:
    """Ensure all demo maze PNGs exist on disk and return their metadata."""
    classic_path = os.path.join(samples_dir, "classic_10x10.png")
    dense_path = os.path.join(samples_dir, "dense_18x18.png")
    circular_path = os.path.join(samples_dir, "circular_maze.png")

    if all(os.path.exists(p) for p in (classic_path, dense_path, circular_path)):
        return SAMPLES_METADATA

    os.makedirs(samples_dir, exist_ok=True)

    if not os.path.exists(classic_path):
        cv2.imwrite(classic_path, _generate_rect_maze(10, 10, 32, 5, 24, seed=42))

    if not os.path.exists(dense_path):
        cv2.imwrite(dense_path, _generate_rect_maze(18, 18, 22, 4, 20, seed=108))

    if not os.path.exists(circular_path):
        cv2.imwrite(circular_path, _generate_circular_maze(440, rings=6, sectors=12, seed=17))

    return SAMPLES_METADATA
