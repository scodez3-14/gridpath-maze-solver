"""Step 1 Demo: Convert a maze PNG image into a 2D NumPy grid of 0s and 1s."""

import cv2
import numpy as np


def image_to_binary_grid(image_path: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    # 1. Load original color image (BGR: 3 channels)
    color_img = cv2.imread(image_path)
    if color_img is None:
        raise FileNotFoundError(f"Could not read image: {image_path}")

    # 2. Convert to Grayscale (1 channel: 0..255)
    gray = cv2.cvtColor(color_img, cv2.COLOR_BGR2GRAY)

    # 3. Threshold to pure Black (0) and White (255) using Otsu's method
    thresh_val, binary_255 = cv2.threshold(
        gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )

    # 4. Convert 0/255 -> 0/1 NumPy array (0 = wall, 1 = walkable path)
    grid = (binary_255 == 255).astype(np.uint8)

    print(f"Loaded image      : {image_path}")
    print(f"1. Color shape    : {color_img.shape}  (height, width, BGR channels)")
    print(f"2. Grayscale shape: {gray.shape}  (min={gray.min()}, max={gray.max()})")
    print(f"3. Otsu cutoff    : {thresh_val:.1f}  -> pixels > {thresh_val:.1f} become 255, else 0")
    print(f"4. Binary grid    : shape={grid.shape}, dtype={grid.dtype}, unique={np.unique(grid).tolist()}")
    print(f"   Wall pixels (0): {int(np.sum(grid == 0)):,}")
    print(f"   Path pixels (1): {int(np.sum(grid == 1)):,}")

    return color_img, gray, grid


def print_ascii_preview(grid: np.ndarray, block: int = 8) -> None:
    """Downsample the pixel grid using block-min so thin walls stay visible."""
    h, w = grid.shape
    bh, bw = h // block, w // block
    trimmed = grid[: bh * block, : bw * block]
    small = trimmed.reshape(bh, block, bw, block).min(axis=(1, 3))
    print(f"\nDownsampled {bh}x{bw} view of the whole 0/1 grid (0=wall, 1=path):")
    for row in small:
        print(" ".join(str(v) for v in row))


if __name__ == "__main__":
    _, gray, grid = image_to_binary_grid("sample_mazes/demo_maze.png")

    # Zoom into a 12x16 pixel slice right where the top-left entrance & wall begin
    print("\nZoomed-in raw 12x16 pixel slice at rows 18..29, cols 18..33 (0=wall, 1=path):")
    zoom = grid[18:30, 18:34]
    for row in zoom:
        print(" ".join(str(v) for v in row))

    print_ascii_preview(grid, block=8)
