"""FastAPI web server for the Maze Solver and Path Visualizer."""

from __future__ import annotations

import os
from typing import Optional
import cv2
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from maze_engine.grid_converter import convert_to_binary_grid
from maze_engine.node_detector import detect_start_end_nodes
from maze_engine.preprocessing import preprocess_maze_image
from maze_engine.presets import SAMPLES_METADATA, ensure_sample_mazes
from maze_engine.solver import solve_maze_dijkstra
from maze_engine.visualizer import (
    encode_png_data_url,
    map_grid_to_original,
    render_binary_preview,
    render_solution_overlay,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAMPLES_DIR = os.path.join(BASE_DIR, "sample_mazes")
WEB_DIR = os.path.join(BASE_DIR, "web")

ensure_sample_mazes(SAMPLES_DIR)

app = FastAPI(title="Pathway Maze Solver API", version="1.0.0")
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
app.mount("/samples", StaticFiles(directory=SAMPLES_DIR), name="samples")


@app.get("/", response_class=HTMLResponse)
async def index() -> FileResponse:
    return FileResponse(os.path.join(WEB_DIR, "index.html"))


@app.get("/api/samples")
async def list_samples() -> JSONResponse:
    items = []
    for meta in SAMPLES_METADATA:
        items.append(
            {
                **meta,
                "url": f"/samples/{meta['filename']}",
            }
        )
    return JSONResponse({"samples": items})


@app.post("/api/solve")
async def solve_maze(
    file: Optional[UploadFile] = File(default=None),
    sample_id: Optional[str] = Form(default=None),
    center_path: bool = Form(default=True),
    invert_colors: bool = Form(default=False),
    allow_diagonals: bool = Form(default=False),
    auto_crop: bool = Form(default=True),
    start_x: Optional[float] = Form(default=None),
    start_y: Optional[float] = Form(default=None),
    end_x: Optional[float] = Form(default=None),
    end_y: Optional[float] = Form(default=None),
) -> JSONResponse:
    # 1. Load image bytes either from user upload or built-in sample
    image_bgr: Optional[np.ndarray] = None
    source_name = "Uploaded image"

    if file is not None and file.filename:
        raw = await file.read()
        if len(raw) > 12 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Upload failed. The file is over 12 MB.")
        arr = np.frombuffer(raw, dtype=np.uint8)
        image_bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        source_name = file.filename
        if image_bgr is None:
            raise HTTPException(
                status_code=400,
                detail="Image decode failed. Upload a valid PNG, JPG, or WEBP maze file.",
            )
    elif sample_id:
        match = next((s for s in SAMPLES_METADATA if s["id"] == sample_id), None)
        if not match:
            raise HTTPException(status_code=404, detail="Selected sample maze was not found.")
        sample_path = os.path.join(SAMPLES_DIR, match["filename"])
        image_bgr = cv2.imread(sample_path, cv2.IMREAD_COLOR)
        source_name = match["name"]
    else:
        raise HTTPException(status_code=400, detail="Select a sample maze or upload an image file.")

    # 2. Preprocess: resize, grayscale, Otsu threshold, automatic cropping
    prep = preprocess_maze_image(
        image_bgr,
        max_dimension=520,
        invert_colors=invert_colors,
        auto_crop=auto_crop,
    )

    # 3. Binary grid conversion (0 = wall, 1 = path)
    grid_res = convert_to_binary_grid(prep.binary_cropped)
    grid = grid_res.grid
    crop_h, crop_w = grid.shape
    top, left, bottom, right = prep.crop_box
    orig_h, orig_w = prep.original_bgr.shape[:2]

    # 4. Node detection (convert normalized manual clicks in original image to cropped grid coords)
    manual_start = None
    manual_end = None
    if (
        start_x is not None
        and start_y is not None
        and end_x is not None
        and end_y is not None
    ):
        sx_work = int(round(start_x * orig_w * prep.scale)) - left
        sy_work = int(round(start_y * orig_h * prep.scale)) - top
        ex_work = int(round(end_x * orig_w * prep.scale)) - left
        ey_work = int(round(end_y * orig_h * prep.scale)) - top
        manual_start = (sy_work, sx_work)
        manual_end = (ey_work, ex_work)

    cropped_bgr = prep.working_bgr[top:bottom, left:right]
    nodes = detect_start_end_nodes(
        grid=grid,
        cropped_bgr=cropped_bgr,
        manual_start=manual_start,
        manual_end=manual_end,
    )

    # 5. Dijkstra shortest path search
    solve_res = solve_maze_dijkstra(
        grid=grid,
        start=nodes.start,
        end=nodes.end,
        distance_map=grid_res.distance_map,
        center_path=center_path,
        allow_diagonals=allow_diagonals,
    )

    # Map coordinates back to original image pixels and normalized [0..1] for canvas rendering
    path_orig_xy = map_grid_to_original(solve_res.path, prep.crop_box, prep.scale, (orig_h, orig_w))
    start_orig_xy = map_grid_to_original([nodes.start], prep.crop_box, prep.scale, (orig_h, orig_w))[0]
    end_orig_xy = map_grid_to_original([nodes.end], prep.crop_box, prep.scale, (orig_h, orig_w))[0]
    explore_orig_xy = map_grid_to_original(
        solve_res.exploration_points, prep.crop_box, prep.scale, (orig_h, orig_w)
    )

    # 6. Render visual stage previews
    overlay_bgr = render_solution_overlay(
        prep.original_bgr, path_orig_xy, start_orig_xy, end_orig_xy
    )
    binary_full_preview = render_binary_preview(prep.binary_full)
    binary_crop_preview = render_binary_preview(prep.binary_cropped)

    # Draw crop bounding rectangle onto full binary preview to illustrate Stage 1 cropping
    cv2.rectangle(
        binary_full_preview,
        (left, top),
        (right - 1, bottom - 1),
        (129, 185, 16),
        2,
    )

    # Extract a small 14x20 binary grid patch around the start node for the live 0/1 inspector
    patch_r = 14
    patch_c = 20
    pr0 = int(np.clip(nodes.start[0] - patch_r // 2, 0, max(0, crop_h - patch_r)))
    pc0 = int(np.clip(nodes.start[1] - patch_c // 2, 0, max(0, crop_w - patch_c)))
    grid_patch = grid[pr0 : pr0 + patch_r, pc0 : pc0 + patch_c].tolist()

    # Compact normalized coordinates for smooth HTML5 canvas animation
    path_stride = max(1, len(path_orig_xy) // 1200)
    sampled_path = path_orig_xy[::path_stride]
    if path_orig_xy and sampled_path[-1] != path_orig_xy[-1]:
        sampled_path.append(path_orig_xy[-1])

    norm_path = [[round(x / orig_w, 5), round(y / orig_h, 5)] for x, y in sampled_path]
    norm_explore = [[round(x / orig_w, 5), round(y / orig_h, 5)] for x, y in explore_orig_xy]

    return JSONResponse(
        {
            "found": solve_res.found,
            "source_name": source_name,
            "original_size": [orig_w, orig_h],
            "grid_size": [crop_w, crop_h],
            "crop_box": {
                "top": top,
                "left": left,
                "bottom": bottom,
                "right": right,
            },
            "threshold_value": round(prep.threshold_value, 1),
            "detection_method": nodes.method,
            "start_norm": [round(start_orig_xy[0] / orig_w, 5), round(start_orig_xy[1] / orig_h, 5)],
            "end_norm": [round(end_orig_xy[0] / orig_w, 5), round(end_orig_xy[1] / orig_h, 5)],
            "start_grid": [nodes.start[1], nodes.start[0]],
            "end_grid": [nodes.end[1], nodes.end[0]],
            "metrics": {
                "solve_ms": solve_res.solve_ms,
                "nodes_explored": solve_res.nodes_explored,
                "path_length_px": solve_res.path_length_px,
                "wall_pixels": grid_res.wall_pixels,
                "path_pixels": grid_res.path_pixels,
                "total_cells": int(grid.size),
            },
            "images": {
                "original": encode_png_data_url(prep.original_bgr),
                "binary_full": encode_png_data_url(binary_full_preview),
                "binary_cropped": encode_png_data_url(binary_crop_preview),
                "solved": encode_png_data_url(overlay_bgr),
            },
            "animation": {
                "explore": norm_explore,
                "path": norm_path,
            },
            "grid_patch": {
                "origin": [pc0, pr0],
                "matrix": grid_patch,
            },
        }
    )


@app.exception_handler(404)
async def custom_404_handler(request: Request, exc: HTTPException) -> HTMLResponse:
    if request.url.path.startswith("/api/"):
        return JSONResponse({"detail": exc.detail or "Resource not found."}, status_code=404)
    not_found_path = os.path.join(WEB_DIR, "404.html")
    if os.path.exists(not_found_path):
        return FileResponse(not_found_path, status_code=404)
    return HTMLResponse("<h1>Page not found</h1>", status_code=404)
