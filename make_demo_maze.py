"""Generate a clean demo maze PNG (with outer margin, entrance, and exit)."""

import os
import random
import cv2
import numpy as np


def generate_demo_maze(
    cols: int = 10,
    rows: int = 10,
    cell_size: int = 20,
    wall_thickness: int = 4,
    margin: int = 20,
    seed: int = 42,
    output_path: str = "sample_mazes/demo_maze.png",
) -> str:
    rng = random.Random(seed)

    # Logical grid of cells: track open passages between adjacent cells
    visited = [[False] * cols for _ in range(rows)]
    # Walls removed: edges between (r, c) and neighbor
    passages = set()

    def carve(r: int, c: int) -> None:
        visited[r][c] = True
        dirs = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        rng.shuffle(dirs)
        for dr, dc in dirs:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and not visited[nr][nc]:
                passages.add(((r, c), (nr, nc)))
                passages.add(((nr, nc), (r, c)))
                carve(nr, nc)

    carve(0, 0)

    # Create white canvas (BGR color image, just like a real PNG)
    maze_w = cols * cell_size + wall_thickness
    maze_h = rows * cell_size + wall_thickness
    img_w = maze_w + 2 * margin
    img_h = maze_h + 2 * margin
    img = np.full((img_h, img_w, 3), 255, dtype=np.uint8)

    # Draw walls in dark gray/black
    wall_color = (20, 20, 20)

    for r in range(rows):
        for c in range(cols):
            x1 = margin + c * cell_size
            y1 = margin + r * cell_size
            x2 = x1 + cell_size
            y2 = y1 + cell_size

            # Top wall (leave entrance open at top of (0, 0))
            if r == 0 and c == 0:
                pass
            elif ((r, c), (r - 1, c)) not in passages:
                cv2.rectangle(img, (x1, y1), (x2 + wall_thickness - 1, y1 + wall_thickness - 1), wall_color, -1)

            # Left wall
            if ((r, c), (r, c - 1)) not in passages:
                cv2.rectangle(img, (x1, y1), (x1 + wall_thickness - 1, y2 + wall_thickness - 1), wall_color, -1)

            # Bottom border (leave exit open at bottom of (rows - 1, cols - 1))
            if r == rows - 1 and c != cols - 1:
                cv2.rectangle(img, (x1, y2), (x2 + wall_thickness - 1, y2 + wall_thickness - 1), wall_color, -1)

            # Right border
            if c == cols - 1:
                cv2.rectangle(img, (x2, y1), (x2 + wall_thickness - 1, y2 + wall_thickness - 1), wall_color, -1)

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    cv2.imwrite(output_path, img)
    return output_path


if __name__ == "__main__":
    path = generate_demo_maze()
    print(f"Saved demo maze to: {path}")
