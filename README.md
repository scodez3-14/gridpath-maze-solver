# Gridpath — Maze Solver and Path Visualizer

A modular **Python**, **OpenCV**, **NumPy**, and **Dijkstra's algorithm** web application that turns any maze image (PNG, JPG, or WEBP) into a binary grid, computes the shortest path, and overlays the solved route back onto the original picture with a live animated search visualizer.

---

## Key Features

- **Pixel-Level Image-to-Grid Pipeline:** Works on any random maze image without needing to know logical `m × n` dimensions or wall thickness—supports rectangular, dense, and circular/curved mazes out of the box.
- **Automatic Margin Cropping:** Detects the bounding box of maze walls and trims outer whitespace (while storing exact crop offsets) so the solver cannot bypass the maze around the border.
- **Corridor-Centered Shortest Path:** Uses an OpenCV distance transform (`cv2.distanceTransform`) to weight pixels close to walls higher so Dijkstra glides down corridor midlines instead of scraping corners.
- **Flexible Start & End Detection:** Automatically detects border entrance/exit gaps, circular maze endpoints, or green/red markers—plus interactive click-to-place custom Start and End pins on the canvas.
- **Stage-by-Stage Inspector:** Toggle between the **Solved Path** (animated Dijkstra search wave), **Binary Grid**, **Crop Bounds**, **Original Image**, and a live **`0/1` NumPy Matrix Slice** near the start node.
- **One-Click PNG Export:** Download the untouched original image with the shortest path overlaid cleanly on top.

---

## Architecture

```text
Maze Image  ──▶  Preprocessing   ──▶  Binary Grid    ──▶  Node Detector  ──▶  Dijkstra Solver  ──▶  Overlay Visualizer
(PNG/JPG)        (OpenCV)             (NumPy 0/1)         (Auto/Manual)       (heapq + Weights)     (Original Color)
```

### Project Structure

```text
maze-solver/
├── api/
│   └── index.py               # Vercel serverless entrypoint exporting FastAPI app
├── maze_engine/
│   ├── preprocessing.py       # Resize, grayscale, Otsu threshold, noise cleanup, auto-crop
│   ├── grid_converter.py      # 0/1 uint8 NumPy matrix + wall-clearance distance transform
│   ├── node_detector.py       # Border opening scan, color pins, circular detection, manual snap
│   ├── solver.py              # Weighted Dijkstra shortest path (4-way / 8-way) with heapq
│   ├── visualizer.py          # Reprojects solved path onto original color image
│   └── presets.py             # Generates built-in Classic, Dense, and Circular demo mazes
├── sample_mazes/              # Built-in demo maze PNGs
├── web/
│   ├── index.html             # Interactive solver studio & pipeline walkthrough
│   ├── styles.css             # Dark-mode design system (Geist + Geist Mono)
│   ├── app.js                 # HTML5 Canvas search animation, node picking, live API client
│   ├── 404.html               # Branded 404 page
│   └── favicon.svg            # App icon
├── server.py                  # FastAPI backend & static file server
├── requirements.txt           # Python dependencies (uses opencv-python-headless)
└── vercel.json                # Vercel Python deployment configuration
```

---

## Running Locally

### 1. Clone and install dependencies

```bash
git clone https://github.com/scodez3-14/gridpath-maze-solver.git
cd gridpath-maze-solver
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Start the FastAPI server

```bash
uvicorn server:app --reload --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** in your browser.

---

## API Reference

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/api/samples` | `GET` | Lists the built-in demo maze presets and image URLs |
| `/api/solve` | `POST` | Multipart form upload accepting `file` or `sample_id`, solver flags (`center_path`, `auto_crop`, `allow_diagonals`, `invert_colors`), and optional normalized `start_x`, `start_y`, `end_x`, `end_y` coordinates |

---

## Deploying to Vercel

This repository is preconfigured for Vercel Python serverless deployment via `api/index.py`, `vercel.json`, and `requirements.txt` (`opencv-python-headless`).

1. Push the repository to GitHub.
2. Import the repository at [vercel.com/new](https://vercel.com/new) (or run `vercel --prod` with the Vercel CLI).
3. Vercel automatically installs `requirements.txt` and routes all traffic through `api/index.py`.

---

## Tech Stack

- **Backend:** Python 3, FastAPI, OpenCV (`opencv-python-headless`), NumPy
- **Algorithm:** Weighted Dijkstra's Shortest Path (`heapq`), Otsu Thresholding, Connected Components Cleanup, Euclidean Distance Transform
- **Frontend:** Vanilla HTML5 Canvas, CSS Custom Properties, JavaScript (`IntersectionObserver`, `requestAnimationFrame`)
