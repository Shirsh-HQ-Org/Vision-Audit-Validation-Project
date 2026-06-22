"""
API endpoints for serving images and data.
"""

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

router = APIRouter()


@router.get("/image/{sample_id}")
async def get_image(sample_id: str, dataset_path: str = ""):
    """Serve an image file from the dataset."""
    if not dataset_path:
        raise HTTPException(status_code=400, detail="Dataset path not provided")

    image_path = Path(dataset_path) / "images" / f"{sample_id}.jpg"

    if not image_path.exists():
        image_path = Path(dataset_path) / "images" / f"{sample_id}.png"

    if not image_path.exists():
        raise HTTPException(status_code=404, detail="Image not found")

    return FileResponse(str(image_path), media_type="image/jpeg")


@router.get("/annotation/{sample_id}")
async def get_annotation(sample_id: str, dataset_path: str = ""):
    """Serve annotation JSON for a sample."""
    if not dataset_path:
        raise HTTPException(status_code=400, detail="Dataset path not provided")

    ann_path = Path(dataset_path) / "annotations" / f"{sample_id}.json"

    if not ann_path.exists():
        raise HTTPException(status_code=404, detail="Annotation not found")

    return FileResponse(str(ann_path), media_type="application/json")


@router.get("/trace/{sample_id}")
async def get_trace(sample_id: str, dataset_path: str = ""):
    """Serve trace JSON for a sample."""
    if not dataset_path:
        raise HTTPException(status_code=400, detail="Dataset path not provided")

    trace_path = Path(dataset_path) / "traces" / f"{sample_id}_trace.json"

    if not trace_path.exists():
        raise HTTPException(status_code=404, detail="Trace not found")

    return FileResponse(str(trace_path), media_type="application/json")
