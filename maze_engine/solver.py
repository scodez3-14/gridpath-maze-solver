"""Dijkstra shortest path solver on a 2D binary NumPy grid."""

from __future__ import annotations

from dataclasses import dataclass
import heapq
import math
import time
import numpy as np


@dataclass
class SolveResult:
    found: bool
    path: list[tuple[int, int]]            # [(row, col), ...] in cropped grid coords
    exploration_points: list[tuple[int, int]]  # Subsampled visit order for live canvas playback
    nodes_explored: int
    path_length_px: float
    solve_ms: float


def solve_maze_dijkstra(
    grid: np.ndarray,
    start: tuple[int, int],
    end: tuple[int, int],
    distance_map: np.ndarray | None = None,
    center_path: bool = True,
    allow_diagonals: bool = False,
    max_animation_points: int = 3600,
) -> SolveResult:
    """Run Dijkstra's algorithm from start to end on a 0/1 NumPy grid."""
    t0 = time.perf_counter()
    h, w = grid.shape
    sr, sc = start
    er, ec = end

    if grid[sr, sc] == 0 or grid[er, ec] == 0:
        return SolveResult(
            found=False,
            path=[],
            exploration_points=[],
            nodes_explored=0,
            path_length_px=0.0,
            solve_ms=(time.perf_counter() - t0) * 1000.0,
        )

    # Precompute per-pixel step cost: slightly penalize pixels close to walls so the
    # shortest path naturally stays centered inside corridors instead of hugging corners.
    if center_path and distance_map is not None:
        max_d = float(np.max(distance_map))
        if max_d > 1.5:
            # Smoothly add penalty for pixels close to walls (d=1 -> high penalty, center -> 0)
            norm_d = np.clip(distance_map / max(2.0, min(max_d, 14.0)), 0.0, 1.0)
            step_penalty = (1.0 - norm_d) ** 2 * 3.5
        else:
            step_penalty = np.zeros((h, w), dtype=np.float32)
    else:
        step_penalty = np.zeros((h, w), dtype=np.float32)

    INF = float("inf")
    dist = np.full((h, w), INF, dtype=np.float64)
    visited = np.zeros((h, w), dtype=np.uint8)
    parent_r = np.full((h, w), -1, dtype=np.int32)
    parent_c = np.full((h, w), -1, dtype=np.int32)

    dist[sr, sc] = 0.0
    heap: list[tuple[float, int, int]] = [(0.0, sr, sc)]

    if allow_diagonals:
        neighbors = (
            (-1, 0, 1.0),
            (1, 0, 1.0),
            (0, -1, 1.0),
            (0, 1, 1.0),
            (-1, -1, 1.41421356),
            (-1, 1, 1.41421356),
            (1, -1, 1.41421356),
            (1, 1, 1.41421356),
        )
    else:
        neighbors = (
            (-1, 0, 1.0),
            (1, 0, 1.0),
            (0, -1, 1.0),
            (0, 1, 1.0),
        )

    explored_all: list[tuple[int, int]] = []
    nodes_explored = 0
    found = False

    grid_list = grid.tolist()
    pen_list = step_penalty.tolist()

    while heap:
        cur_d, r, c = heapq.heappop(heap)
        if visited[r, c]:
            continue
        visited[r, c] = 1
        nodes_explored += 1
        explored_all.append((r, c))

        if r == er and c == ec:
            found = True
            break

        for dr, dc, base_cost in neighbors:
            nr = r + dr
            nc = c + dc
            if 0 <= nr < h and 0 <= nc < w and not visited[nr, nc] and grid_list[nr][nc] == 1:
                # Prevent diagonal corner-cutting through walls
                if dr != 0 and dc != 0:
                    if grid_list[r][nc] == 0 or grid_list[nr][c] == 0:
                        continue
                nd = cur_d + base_cost + pen_list[nr][nc]
                if nd < dist[nr, nc]:
                    dist[nr, nc] = nd
                    parent_r[nr, nc] = r
                    parent_c[nr, nc] = c
                    heapq.heappush(heap, (nd, nr, nc))

    path: list[tuple[int, int]] = []
    path_length_px = 0.0
    if found:
        r, c = er, ec
        while r != -1 and c != -1:
            path.append((int(r), int(c)))
            if r == sr and c == sc:
                break
            pr = int(parent_r[r, c])
            pc = int(parent_c[r, c])
            r, c = pr, pc
        path.reverse()

        for i in range(1, len(path)):
            dr = path[i][0] - path[i - 1][0]
            dc = path[i][1] - path[i - 1][1]
            path_length_px += math.hypot(dr, dc)

    # Subsample exploration trail evenly so the browser animation stays silky smooth
    if len(explored_all) > max_animation_points:
        stride = max(1, len(explored_all) // max_animation_points)
        exploration_points = explored_all[::stride]
    else:
        exploration_points = explored_all

    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    return SolveResult(
        found=found,
        path=path,
        exploration_points=exploration_points,
        nodes_explored=nodes_explored,
        path_length_px=round(path_length_px, 1),
        solve_ms=round(elapsed_ms, 2),
    )
