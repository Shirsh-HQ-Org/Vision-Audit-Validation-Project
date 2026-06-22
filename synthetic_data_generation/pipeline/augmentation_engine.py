"""
augmentation_engine.py
──────────────────────
Implements a 10-stage, physically-motivated augmentation pipeline
that transforms a clean document image into a realistic captured image.

Stage order is physically correct (see taxonomy §Recommended Pipeline Order):
  1  Document render (clean)
  2  Physical document condition (crumple, fold, stain, stamp, fade)
  3  Handwriting / annotation layer
  4  Encapsulation (lamination, plastic sleeve)
  5  Scene composition ← done in background_compositor.py
  6  Lighting simulation (glare, shadows, color cast, vignette)
  7  Camera optics (perspective, barrel distortion, DOF blur)
  8  Sensor / ISP (noise, white balance, dynamic range)
  9  Post-capture compression (JPEG, cascade)
  10 Transmission artefacts (WhatsApp, fax, multi-doc)

IMPORTANT: This version uses SAFE transforms that preserve text readability.
All mesh-based transforms have been replaced with displacement field methods
that guarantee no pixel duplication/corruption.

OpenCV augmentations are integrated for advanced effects when cv2 is available.
"""

from __future__ import annotations

import io
import math
import random
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

# Import tracer for end-to-end debugging
try:
    from .tracer import get_current_tracer
except ImportError:

    def get_current_tracer():
        return None


# Try to import OpenCV augmentations (optional but recommended)
try:
    from . import opencv_augmentations as cv_aug

    CV2_AVAILABLE = True
except ImportError:
    try:
        import opencv_augmentations as cv_aug

        CV2_AVAILABLE = True
    except ImportError:
        CV2_AVAILABLE = False

# ── Utilities ─────────────────────────────────────────────────────────────────


def _np_to_pil(arr: np.ndarray) -> Image.Image:
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    return Image.fromarray(arr)


def _pil_to_np(img: Image.Image) -> np.ndarray:
    return np.array(img.convert("RGB"), dtype=np.float32)


def _load_font(size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)
    except Exception:
        return ImageFont.load_default()


def _safe_displacement_warp(
    img: Image.Image,
    displacement_x: np.ndarray,
    displacement_y: np.ndarray,
    fill_color: tuple = (255, 255, 255),
) -> Image.Image:
    """
    Apply displacement field warping using scipy-style interpolation.
    This is SAFE - it uses proper interpolation instead of mesh transforms
    that can cause pixel duplication/corruption.
    """
    w, h = img.size
    arr = np.array(img.convert("RGB"), dtype=np.float32)

    # Create coordinate grids
    y_coords, x_coords = np.mgrid[0:h, 0:w].astype(np.float32)

    # Apply displacements
    src_x = x_coords + displacement_x
    src_y = y_coords + displacement_y

    # Clamp to image bounds
    src_x = np.clip(src_x, 0, w - 1)
    src_y = np.clip(src_y, 0, h - 1)

    # Bilinear interpolation
    x0 = np.floor(src_x).astype(np.int32)
    x1 = np.minimum(x0 + 1, w - 1)
    y0 = np.floor(src_y).astype(np.int32)
    y1 = np.minimum(y0 + 1, h - 1)

    dx = src_x - x0
    dy = src_y - y0

    result = np.zeros_like(arr)
    for c in range(3):
        channel = arr[:, :, c]
        v00 = channel[y0, x0]
        v01 = channel[y0, x1]
        v10 = channel[y1, x0]
        v11 = channel[y1, x1]

        result[:, :, c] = v00 * (1 - dx) * (1 - dy) + v01 * dx * (1 - dy) + v10 * (1 - dx) * dy + v11 * dx * dy

    return _np_to_pil(result)


# ── Stage 2: Physical document condition ─────────────────────────────────────


def apply_yellowing(arr: np.ndarray, intensity: float) -> np.ndarray:
    """Simulate acid-yellowing: shift toward warm tan."""
    yellow = np.array([255, 240, 180], dtype=np.float32)
    t = intensity * 0.45
    return arr * (1 - t) + yellow * t


def apply_fold_lines(arr: np.ndarray, rng: random.Random, n_folds: int = 2) -> np.ndarray:
    """Draw thin shadow lines simulating fold creases."""
    h, w = arr.shape[:2]
    result = arr.copy()
    for _ in range(n_folds):
        if rng.random() < 0.5:  # horizontal fold
            y = rng.randint(h // 5, 4 * h // 5)
            shadow = rng.uniform(0.70, 0.88)
            thickness = rng.randint(1, 2)
            result[y : y + thickness, :] = result[y : y + thickness, :] * shadow
        else:  # vertical fold
            x = rng.randint(w // 5, 4 * w // 5)
            shadow = rng.uniform(0.70, 0.88)
            thickness = rng.randint(1, 2)
            result[:, x : x + thickness] = result[:, x : x + thickness] * shadow
    return result


def apply_curl_warp(img: Image.Image, rng: random.Random, intensity: float = 0.2) -> Image.Image:
    """
    Simulate page curl using SAFE displacement field warping.
    Uses smooth sinusoidal displacement instead of dangerous mesh transforms.
    """
    w, h = img.size

    # Create smooth curl displacement using sine waves
    y_grid, x_grid = np.mgrid[0:h, 0:w].astype(np.float32)

    # Edge curl effect - stronger at edges
    edge_x = np.minimum(x_grid / w, 1 - x_grid / w) * 2
    edge_y = np.minimum(y_grid / h, 1 - y_grid / h) * 2
    edge_factor = np.clip(1 - np.minimum(edge_x, edge_y), 0, 1)

    # Maximum displacement (very conservative to preserve readability)
    max_disp = intensity * min(w, h) * 0.015

    # Sine-based displacement for natural curl
    phase = rng.uniform(0, 2 * math.pi)
    displacement_x = np.sin(y_grid / h * math.pi * 2 + phase) * edge_factor * max_disp
    displacement_y = np.sin(x_grid / w * math.pi * 2 + phase * 0.7) * edge_factor * max_disp * 0.5

    return _safe_displacement_warp(img, displacement_x, displacement_y)


def apply_torn_or_punched_edges(img: Image.Image, rng: random.Random) -> Image.Image:
    """Add binder punch holes only (no torn edges which destroy content)."""
    result = img.convert("RGBA")
    w, h = result.size
    mask = Image.new("L", result.size, 255)
    d = ImageDraw.Draw(mask)

    # Only add small punch holes at the left edge (binder margin)
    if rng.random() < 0.8:
        for y in (int(h * 0.22), int(h * 0.50), int(h * 0.78)):
            x = 22  # Left margin only
            radius = rng.randint(8, 12)
            d.ellipse([x - radius, y - radius, x + radius, y + radius], fill=0)

    result.putalpha(mask)
    bg = Image.new("RGBA", result.size, (255, 255, 255, 255))
    bg.alpha_composite(result)
    return bg.convert("RGB")


def apply_crumple(img: Image.Image, rng: random.Random, intensity: float = 0.2) -> Image.Image:
    """
    Simulate crumpled paper using SAFE Perlin-like noise displacement.
    This replaces the dangerous mesh-based transform that caused corruption.
    """
    w, h = img.size

    # Generate smooth multi-octave noise for displacement
    noise_scale_x = rng.uniform(4, 8)
    noise_scale_y = rng.uniform(4, 8)

    y_grid, x_grid = np.mgrid[0:h, 0:w].astype(np.float32)

    # Multi-frequency noise for natural crumple appearance
    displacement_x = np.zeros((h, w), dtype=np.float32)
    displacement_y = np.zeros((h, w), dtype=np.float32)

    max_disp = intensity * min(w, h) * 0.012  # Very conservative

    for freq_mult, amp in [(1.0, 1.0), (2.0, 0.5), (4.0, 0.25)]:
        freq_x = noise_scale_x * freq_mult
        freq_y = noise_scale_y * freq_mult

        phase_x = rng.uniform(0, 2 * math.pi)
        phase_y = rng.uniform(0, 2 * math.pi)

        displacement_x += np.sin(x_grid / w * freq_x * math.pi + phase_x) * np.sin(y_grid / h * freq_y * math.pi + phase_y) * max_disp * amp
        displacement_y += (
            np.sin(x_grid / w * freq_y * math.pi + phase_y * 1.3) * np.sin(y_grid / h * freq_x * math.pi + phase_x * 0.7) * max_disp * amp * 0.7
        )

    # Add some shadow effect along crumple ridges
    result_img = _safe_displacement_warp(img, displacement_x, displacement_y)

    # Add subtle shadow/highlight for 3D effect
    arr = _pil_to_np(result_img)
    gradient_mag = np.sqrt(np.gradient(displacement_x, axis=1) ** 2 + np.gradient(displacement_y, axis=0) ** 2)
    gradient_mag = gradient_mag / (gradient_mag.max() + 1e-6)
    shadow = 1.0 - gradient_mag[:, :, np.newaxis] * 0.15 * intensity
    arr = arr * shadow

    return _np_to_pil(arr)


def apply_stain(arr: np.ndarray, rng: random.Random, stain_type: str = "coffee") -> np.ndarray:
    """Add a translucent stain blob."""
    h, w = arr.shape[:2]
    result = arr.copy()
    cx = rng.randint(w // 4, 3 * w // 4)
    cy = rng.randint(h // 4, 3 * h // 4)
    rx = rng.randint(30, 100)
    ry = rng.randint(20, 80)
    alpha = rng.uniform(0.06, 0.18)

    stain_colors = {
        "coffee": (101, 67, 33),
        "water": (200, 210, 230),
        "oil": (220, 200, 150),
        "ink": (10, 10, 80),
    }
    color = np.array(stain_colors.get(stain_type, stain_colors["coffee"]), dtype=np.float32)

    y_idx, x_idx = np.ogrid[:h, :w]
    mask = ((x_idx - cx) ** 2 / rx**2 + (y_idx - cy) ** 2 / ry**2) <= 1.0
    result[mask] = result[mask] * (1 - alpha) + color * alpha

    # Subtle tide-mark ring
    ring = ((x_idx - cx) ** 2 / rx**2 + (y_idx - cy) ** 2 / ry**2 >= 0.85) & ((x_idx - cx) ** 2 / rx**2 + (y_idx - cy) ** 2 / ry**2 <= 1.05)
    result[ring] = result[ring] * 0.85 + color * 0.15

    return result


def apply_dust_smudge_soot(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    h, w = arr.shape[:2]
    result = arr.copy()
    density = rng.uniform(0.001, 0.008)
    mask = np.random.default_rng(rng.randint(0, 2**31 - 1)).random((h, w)) < density
    result[mask] *= rng.uniform(0.50, 0.80)

    # Add a couple of subtle smudge blobs
    for _ in range(rng.randint(1, 3)):
        cx = rng.randint(0, w)
        cy = rng.randint(0, h)
        rx = rng.randint(20, 80)
        ry = rng.randint(8, 40)
        y_idx, x_idx = np.ogrid[:h, :w]
        blob = np.exp(-((x_idx - cx) ** 2 / (2 * rx**2) + (y_idx - cy) ** 2 / (2 * ry**2)))[:, :, None]
        result = result * (1 - blob * rng.uniform(0.08, 0.20))
    return result


def apply_water_mould_damage(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    """Simulate water damage and mould spots on aged documents."""
    h, w = arr.shape[:2]
    result = arr.copy()

    # Water stain with irregular edge
    num_stains = rng.randint(1, 3)
    for _ in range(num_stains):
        cx = rng.randint(w // 4, 3 * w // 4)
        cy = rng.randint(h // 4, 3 * h // 4)
        rx = rng.randint(60, 180)
        ry = rng.randint(40, 120)

        y_idx, x_idx = np.ogrid[:h, :w]
        # Irregular boundary using noise
        noise_seed = rng.randint(0, 2**31 - 1)
        noise_rng = np.random.default_rng(noise_seed)
        edge_noise = noise_rng.normal(0, 0.15, (h, w))

        dist = np.sqrt(((x_idx - cx) / rx) ** 2 + ((y_idx - cy) / ry) ** 2)
        mask = dist + edge_noise < 1.0

        # Darken edges (tide mark)
        edge_mask = (dist > 0.7) & (dist < 1.1)
        result[edge_mask] = result[edge_mask] * 0.85

        # Slight yellowing inside stain
        stain_color = np.array([245, 235, 210], dtype=np.float32)
        alpha = rng.uniform(0.08, 0.18)
        result[mask] = result[mask] * (1 - alpha) + stain_color * alpha

    # Mould spots (small dark greenish/brown spots)
    num_mould = rng.randint(3, 12)
    for _ in range(num_mould):
        mx = rng.randint(0, w)
        my = rng.randint(0, h)
        mr = rng.randint(3, 12)

        y_idx, x_idx = np.ogrid[:h, :w]
        spot = ((x_idx - mx) ** 2 + (y_idx - my) ** 2) < mr**2

        mould_color = np.array(
            [rng.randint(40, 80), rng.randint(50, 90), rng.randint(30, 60)],
            dtype=np.float32,
        )
        alpha = rng.uniform(0.3, 0.6)
        result[spot] = result[spot] * (1 - alpha) + mould_color * alpha

    return result


def apply_ink_diffusion(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    """Simulate ink spreading due to humidity/dampness (monsoon effect)."""
    h, w = arr.shape[:2]
    result = arr.copy()

    # Detect dark regions (ink/text)
    grey = arr.mean(axis=2)
    ink_mask = grey < 120

    # Create diffusion kernel
    kernel_size = rng.randint(3, 7)
    if kernel_size % 2 == 0:
        kernel_size += 1

    # Slight blur on ink regions only
    from PIL import Image, ImageFilter

    pil_img = _np_to_pil(arr)
    blurred = pil_img.filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.8, 2.0)))
    blurred_arr = _pil_to_np(blurred)

    # Apply blur only where there's ink, with gradient falloff
    ink_regions = ink_mask[:, :, None].astype(np.float32)

    # Expand ink regions slightly (simulates spreading)
    from scipy.ndimage import binary_dilation, gaussian_filter

    dilated_mask = binary_dilation(ink_mask, iterations=rng.randint(1, 3))
    spread_mask = gaussian_filter(dilated_mask.astype(np.float32), sigma=2)
    spread_mask = spread_mask[:, :, None]

    # Blend: spread the ink into surrounding areas
    alpha = rng.uniform(0.15, 0.35)
    result = result * (1 - spread_mask * alpha) + blurred_arr * spread_mask * alpha

    # Slight overall paper dampness (warmer tone)
    damp_tint = np.array([250, 245, 235], dtype=np.float32)
    result = result * 0.95 + damp_tint * 0.05

    return np.clip(result, 0, 255)


def apply_bleed_through(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    flipped = np.flip(arr, axis=1)
    grey = flipped.mean(axis=2, keepdims=True)
    text_like = np.clip((180 - grey) / 180, 0, 1)
    tint = np.array([90, 70, 55], dtype=np.float32)
    alpha = text_like * rng.uniform(0.04, 0.12)
    return arr * (1 - alpha) + tint * alpha


def apply_moire(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[:h, :w]
    freq = rng.uniform(0.05, 0.12)
    pattern = np.sin(xx * freq + yy * freq * rng.uniform(0.2, 0.8)) * rng.uniform(3, 10)
    return np.clip(arr + pattern[:, :, None], 0, 255)


def apply_scan_lines(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    result = arr.copy()
    h = arr.shape[0]
    for _ in range(rng.randint(2, 6)):
        y = rng.randint(0, h - 1)
        result[y : y + 1] *= rng.uniform(0.55, 0.80)
    return result


def apply_low_ink_banding(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    result = arr.copy()
    h = arr.shape[0]
    spacing = rng.randint(12, 30)
    for y in range(0, h, spacing):
        band_h = rng.randint(1, 2)
        factor = rng.uniform(0.75, 0.92)
        result[y : y + band_h] = result[y : y + band_h] * factor + 255 * (1 - factor) * 0.3
    return result


def apply_ink_smear(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    img = _np_to_pil(arr)
    smear = img.filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.8, 2.0)))
    mask = Image.fromarray((255 - np.clip(arr.mean(axis=2), 0, 255)).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
    mask = mask.point(lambda p: int(p * rng.uniform(0.06, 0.20)))
    img.paste(smear, (rng.randint(-4, 4), rng.randint(-2, 2)), mask)
    return _pil_to_np(img)


def apply_toner_variation(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    h, w = arr.shape[:2]
    x = np.linspace(0, math.pi * rng.uniform(2, 5), w)
    band = (np.sin(x) * rng.uniform(3, 10))[None, :, None]
    speckle = np.random.default_rng(rng.randint(0, 2**31 - 1)).normal(0, rng.uniform(1, 4), arr.shape)
    return np.clip(arr + band + speckle, 0, 255)


def apply_dot_matrix_effect(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    h, w = arr.shape[:2]
    # Very mild pixelation - preserve readability
    factor = 2
    small = Image.fromarray(arr.astype(np.uint8)).resize((max(1, w // factor), max(1, h // factor)), Image.Resampling.BILINEAR)
    result = small.resize((w, h), Image.Resampling.BILINEAR)
    return _pil_to_np(result)


def apply_stamp(img: Image.Image, rng: random.Random, stamp_type: str = "PAID") -> Image.Image:
    """Overlay a rubber-stamp impression."""
    result = img.copy()
    w, h = img.size

    colors = {
        "PAID": (180, 20, 20),
        "CANCELLED": (160, 20, 20),
        "RECEIVED": (20, 100, 20),
        "APPROVED": (20, 20, 160),
        "ORIGINAL": (100, 20, 100),
    }
    color = colors.get(stamp_type, (150, 30, 30))

    cx = rng.randint(int(w * 0.5), int(w * 0.85))
    cy = rng.randint(int(h * 0.4), int(h * 0.75))
    angle = rng.uniform(-25, 25)

    font_size = rng.randint(50, 90)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", font_size)
    except Exception:
        font = ImageFont.load_default()

    txt_img = Image.new("RGBA", (300, 120), (0, 0, 0, 0))
    td = ImageDraw.Draw(txt_img)

    border_alpha = rng.randint(180, 230)
    fill_alpha = rng.randint(130, 180)
    td.rectangle([4, 4, 295, 115], outline=color + (border_alpha,), width=4)
    td.text((20, 20), stamp_type, font=font, fill=color + (fill_alpha,))

    rotated = txt_img.rotate(angle, expand=True)
    px = cx - rotated.width // 2
    py = cy - rotated.height // 2
    result.paste(rotated, (px, py), rotated)
    return result


def apply_thermal_fade(arr: np.ndarray, rng: random.Random, direction: str = "bottom") -> np.ndarray:
    """Fade thermal paper print progressively - MILD version."""
    h, w = arr.shape[:2]
    result = arr.copy()
    intensity = rng.uniform(0.15, 0.45)  # Reduced intensity

    gradient = np.linspace(0, 1, h, dtype=np.float32)
    if direction == "top":
        gradient = gradient[::-1]
    elif direction == "all":
        gradient = np.ones(h, dtype=np.float32) * rng.uniform(0.15, 0.35)

    for i in range(h):
        fade = gradient[i] * intensity
        result[i] = result[i] * (1 - fade) + 255 * fade

    return result


# ── Stage 3: Handwriting / annotation ────────────────────────────────────────


def apply_handwritten_correction(img: Image.Image, rng: random.Random) -> Image.Image:
    """Simulate a strikethrough + handwritten correction on a random region."""
    result = img.copy()
    draw = ImageDraw.Draw(result)
    w, h = img.size

    y_pos = rng.randint(int(h * 0.3), int(h * 0.8))
    x_start = rng.randint(int(w * 0.5), int(w * 0.7))
    x_end = x_start + rng.randint(60, 150)
    color = rng.choice([(0, 0, 180), (0, 120, 0), (180, 0, 0)])

    draw.line([(x_start, y_pos), (x_end, y_pos + 2)], fill=color, width=2)

    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", rng.randint(14, 22))
    except Exception:
        font = ImageFont.load_default()

    correction = str(rng.randint(1000, 999999))
    draw.text((x_start, y_pos - 28), correction, font=font, fill=color)
    return result


def apply_margin_annotation(img: Image.Image, rng: random.Random) -> Image.Image:
    """Add a margin annotation (circled number or text query)."""
    result = img.copy()
    draw = ImageDraw.Draw(result)
    w, h = img.size

    if rng.random() < 0.5:
        x = rng.randint(5, 50)
    else:
        x = rng.randint(w - 55, w - 10)
    y = rng.randint(int(h * 0.2), int(h * 0.8))
    color = rng.choice([(200, 0, 0), (0, 0, 200), (0, 150, 0)])

    ann_texts = ["?", "✓", "Check", "Query", "OK", "Verify", "TBC", "GL 4001"]
    txt = rng.choice(ann_texts)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
    except Exception:
        font = ImageFont.load_default()
    draw.text((x, y), txt, font=font, fill=color)
    if rng.random() < 0.4:
        draw.ellipse([x - 4, y - 4, x + 35, y + 20], outline=color, width=2)
    return result


def apply_signature(img: Image.Image, rng: random.Random) -> Image.Image:
    """Add a rough signature-like scrawl in the signature block area."""
    result = img.copy()
    draw = ImageDraw.Draw(result)
    w, h = img.size

    sx = rng.randint(int(w * 0.6), int(w * 0.8))
    sy = rng.randint(int(h * 0.75), int(h * 0.88))
    color = (0, 0, 180)

    points = [(sx, sy)]
    cx = sx
    for _ in range(6):
        cx += rng.randint(8, 20)
        cy = sy + rng.randint(-12, 12)
        points.append((cx, cy))

    if len(points) >= 2:
        draw.line(points, fill=color, width=2)
    return result


# ── Stage 4: Encapsulation ────────────────────────────────────────────────────


def apply_lamination_bubbles(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    """Add Newton's ring-like interference - MILD version."""
    h, w = arr.shape[:2]
    result = arr.copy()
    n_bubbles = rng.randint(1, 3)
    for _ in range(n_bubbles):
        cx = rng.randint(0, w)
        cy = rng.randint(0, h)
        r = rng.randint(15, 40)
        y_idx, x_idx = np.ogrid[:h, :w]
        dist = np.sqrt((x_idx - cx) ** 2 + (y_idx - cy) ** 2)
        ring = (dist > r - 2) & (dist < r + 2)
        freq = 2 * math.pi * dist[ring] / r
        rainbow = np.stack([np.sin(freq), np.sin(freq + 2), np.sin(freq + 4)], axis=-1) * 10
        result[ring] = np.clip(result[ring] + rainbow, 0, 255)
    return result


def apply_lamination_scratches(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    img = _np_to_pil(arr).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(rng.randint(1, 4)):
        x0 = rng.randint(0, img.width)
        y0 = rng.randint(0, img.height)
        d.line(
            [(x0, y0), (x0 + rng.randint(-40, 70), y0 + rng.randint(40, 150))],
            fill=(255, 255, 255, rng.randint(30, 70)),
            width=1,
        )
    return _pil_to_np(img.convert("RGB"))


def apply_plastic_sleeve(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    # Very mild displacement + slight tint
    img = _np_to_pil(arr)
    h, w = img.size[1], img.size[0]

    # Minimal displacement
    displacement_x = np.random.default_rng(rng.randint(0, 2**31 - 1)).normal(0, 0.5, (h, w)).astype(np.float32)
    displacement_y = np.random.default_rng(rng.randint(0, 2**31 - 1)).normal(0, 0.5, (h, w)).astype(np.float32)

    result = _safe_displacement_warp(img, displacement_x, displacement_y)
    arr2 = _pil_to_np(result)

    tint = np.array(
        rng.choice([(220, 235, 255), (235, 255, 245), (255, 245, 230)]),
        dtype=np.float32,
    )
    arr2 = arr2 * 0.96 + tint * 0.04
    return arr2


# ── Stage 6: Lighting simulation ─────────────────────────────────────────────


def apply_brightness_contrast(img: Image.Image, brightness: float, contrast: float) -> Image.Image:
    img = ImageEnhance.Brightness(img).enhance(brightness)
    img = ImageEnhance.Contrast(img).enhance(contrast)
    return img


def apply_glare(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    """Add a specular glare hotspot - REDUCED intensity."""
    h, w = arr.shape[:2]
    cx = rng.randint(w // 4, 3 * w // 4)
    cy = rng.randint(h // 4, 3 * h // 4)
    rx = rng.randint(int(w * 0.05), int(w * 0.15))
    ry = rng.randint(int(h * 0.05), int(h * 0.12))
    intensity = rng.uniform(0.25, 0.55)  # Reduced from 0.5-1.0

    y_idx, x_idx = np.ogrid[:h, :w]
    gauss = np.exp(-((x_idx - cx) ** 2 / (2 * rx**2) + (y_idx - cy) ** 2 / (2 * ry**2)))
    bloom = gauss[:, :, np.newaxis] * intensity * 255
    return np.clip(arr + bloom, 0, 255)


def apply_shadow_band(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    """Cast a hard shadow stripe - MILD version."""
    h, w = arr.shape[:2]
    n_bands = rng.randint(1, 3)
    result = arr.copy()
    for _ in range(n_bands):
        y = rng.randint(0, h)
        bh = rng.randint(3, 12)
        alpha = rng.uniform(0.15, 0.35)  # Reduced
        result[y : y + bh, :] = result[y : y + bh, :] * (1 - alpha)
    return result


def apply_color_cast(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    """Apply a color temperature / tint shift - MILD version."""
    cast_type = rng.choice(["sodium", "cool", "warm", "fluorescent"])
    shifts = {
        "sodium": np.array([25, 10, -30], dtype=np.float32),
        "cool": np.array([-15, -4, 20], dtype=np.float32),
        "warm": np.array([20, 8, -15], dtype=np.float32),
        "fluorescent": np.array([-8, 10, -8], dtype=np.float32),
    }
    shift = shifts[cast_type] * rng.uniform(0.2, 0.6)
    return np.clip(arr + shift, 0, 255)


def apply_gradient_color_cast(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    h, w = arr.shape[:2]
    left = np.array(
        [rng.uniform(-15, 15), rng.uniform(-10, 15), rng.uniform(-15, 20)],
        dtype=np.float32,
    )
    right = np.array(
        [rng.uniform(-15, 25), rng.uniform(-8, 15), rng.uniform(-20, 15)],
        dtype=np.float32,
    )
    t = np.linspace(0, 1, w, dtype=np.float32)[None, :, None]
    cast = left * (1 - t) + right * t
    return np.clip(arr + cast, 0, 255)


def apply_fluorescent_banding(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    h, w = arr.shape[:2]
    yy = np.arange(h, dtype=np.float32)[:, None]
    band = 1.0 - (np.sin(yy / rng.uniform(10, 25)) > 0.85).astype(np.float32) * rng.uniform(0.06, 0.15)
    return arr * band[:, :, None]


def apply_venetian_shadow(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    result = arr.copy()
    h, w = arr.shape[:2]
    spacing = rng.randint(25, 55)
    width = rng.randint(3, 10)
    for y in range(-spacing, h + spacing, spacing):
        yy = y + rng.randint(-3, 3)
        result[max(0, yy) : min(h, yy + width), :] *= rng.uniform(0.60, 0.85)
    return result


def apply_phone_ring_reflection(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    h, w = arr.shape[:2]
    result = arr.copy()
    cx = rng.randint(w // 3, 2 * w // 3)
    cy = rng.randint(h // 4, 3 * h // 4)
    r = rng.randint(45, 100)
    yy, xx = np.ogrid[:h, :w]
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    ring = (dist > r - 4) & (dist < r + 4)
    result[ring] = np.clip(result[ring] * 0.80 + 255 * 0.20, 0, 255)
    return result


def apply_vignette(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    """Darken image corners - MILD version."""
    h, w = arr.shape[:2]
    strength = rng.uniform(0.15, 0.40)
    y_idx, x_idx = np.ogrid[:h, :w]
    cx, cy = w / 2, h / 2
    dist = np.sqrt((x_idx - cx) ** 2 / cx**2 + (y_idx - cy) ** 2 / cy**2)
    mask = np.clip(1 - dist * strength, 0.35, 1.0)[:, :, np.newaxis]
    return arr * mask


# ── Stage 7: Camera optics ────────────────────────────────────────────────────


def apply_perspective_warp(img: Image.Image, rng: random.Random, magnitude: float = 0.08) -> tuple[Image.Image, np.ndarray]:
    """
    Apply a random perspective warp using SAFE coefficient method.
    Returns (warped_image, transform_matrix_3x3).
    """
    w, h = img.size
    max_d = min(magnitude, 0.12)  # Cap magnitude

    def jit():
        return rng.uniform(-max_d, max_d)

    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32(
        [
            [w * jit(), h * jit()],
            [w + w * jit(), h * jit()],
            [w + w * jit(), h + h * jit()],
            [w * jit(), h + h * jit()],
        ]
    )

    # Clip to reasonable range
    dst[:, 0] = np.clip(dst[:, 0], -w * 0.15, w * 1.15)
    dst[:, 1] = np.clip(dst[:, 1], -h * 0.15, h * 1.15)

    # Compute perspective coefficients
    coeffs = _find_perspective_coeffs(dst.tolist(), src.tolist())

    warped = img.transform((w, h), Image.PERSPECTIVE, coeffs, Image.BICUBIC, fillcolor=(255, 255, 255))

    M = _build_homography(src, dst)
    return warped, M


def _find_perspective_coeffs(pa: list[tuple], pb: list[tuple]) -> list[float]:
    """Solve for PIL PERSPECTIVE coefficients."""
    matrix = []
    for (x1, y1), (x2, y2) in zip(pa, pb, strict=False):
        matrix.append([x1, y1, 1, 0, 0, 0, -x2 * x1, -x2 * y1])
        matrix.append([0, 0, 0, x1, y1, 1, -y2 * x1, -y2 * y1])
    A = np.matrix(matrix, dtype=np.float64)
    B = np.array(pa).reshape(8)
    res = np.linalg.lstsq(A, B, rcond=None)[0]
    return np.array(res).flatten().tolist()


def _build_homography(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    """Simple DLT homography (3×3)."""
    A = []
    for (x, y), (xp, yp) in zip(src, dst, strict=False):
        A.append([-x, -y, -1, 0, 0, 0, x * xp, y * xp, xp])
        A.append([0, 0, 0, -x, -y, -1, x * yp, y * yp, yp])
    A = np.array(A)
    _, _, Vt = np.linalg.svd(A)
    H = Vt[-1].reshape(3, 3)
    H /= H[2, 2]
    return H


def apply_gaussian_blur(img: Image.Image, sigma: float) -> Image.Image:
    radius = max(0.5, min(sigma * 1.5, 3))  # Cap blur radius
    return img.filter(ImageFilter.GaussianBlur(radius=radius))


def apply_radial_edge_blur(img: Image.Image, rng: random.Random) -> Image.Image:
    w, h = img.size
    blurred = img.filter(ImageFilter.GaussianBlur(radius=rng.uniform(1.5, 3.0)))
    yy, xx = np.ogrid[:h, :w]
    cx, cy = w / 2, h / 2
    dist = np.sqrt((xx - cx) ** 2 / cx**2 + (yy - cy) ** 2 / cy**2)
    mask = Image.fromarray(np.clip((dist - 0.5) / 0.5 * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(20))
    result = img.copy()
    result.paste(blurred, (0, 0), mask)
    return result


def apply_motion_blur(arr: np.ndarray, length: int, angle: float) -> np.ndarray:
    """Mild motion blur using line kernel."""
    length = min(length, 10)  # Cap length
    if length < 3:
        return arr

    rad = math.radians(angle)
    kernel = np.zeros((length, length), dtype=np.float32)
    cx = cy = length // 2
    for i in range(length):
        x = cx + int((i - cx) * math.cos(rad))
        y = cy + int((i - cx) * math.sin(rad))
        if 0 <= x < length and 0 <= y < length:
            kernel[y, x] = 1.0
    s = kernel.sum()
    if s > 0:
        kernel /= s

    from PIL import ImageFilter as IF

    result = np.zeros_like(arr)
    for c in range(3):
        channel = Image.fromarray(arr[:, :, c].astype(np.uint8))
        try:
            blurred = channel.filter(
                IF.Kernel(
                    size=(length, length),
                    kernel=kernel.flatten().tolist(),
                    scale=1.0,
                )
            )
            result[:, :, c] = np.array(blurred)
        except Exception:
            result[:, :, c] = arr[:, :, c]
    return result.astype(np.float32)


def apply_barrel_distortion(img: Image.Image, rng: random.Random, k1: float = 0.03) -> Image.Image:
    """
    Mild barrel distortion using safe displacement field.
    """
    w, h = img.size
    cx, cy = w / 2, h / 2

    y_grid, x_grid = np.mgrid[0:h, 0:w].astype(np.float32)

    # Normalized coordinates
    nx = (x_grid - cx) / cx
    ny = (y_grid - cy) / cy
    r2 = nx**2 + ny**2

    # Distortion factor
    k1 = min(k1, 0.06)  # Cap distortion
    factor = k1 * r2

    # Displacement
    displacement_x = nx * factor * cx
    displacement_y = ny * factor * cy

    return _safe_displacement_warp(img, displacement_x, displacement_y)


# ── Stage 8: Sensor / ISP ─────────────────────────────────────────────────────


def apply_gaussian_noise(arr: np.ndarray, sigma: float) -> np.ndarray:
    sigma = min(sigma, 15)  # Cap noise
    noise = np.random.normal(0, sigma, arr.shape).astype(np.float32)
    return np.clip(arr + noise, 0, 255)


def apply_hdr_ghost(img: Image.Image, rng: random.Random) -> Image.Image:
    shifted = Image.new("RGB", img.size, "white")
    shifted.paste(img, (rng.randint(-2, 2), rng.randint(-2, 2)))
    return Image.blend(img, shifted, rng.uniform(0.05, 0.12))


def apply_channel_clipping(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    result = arr.copy()
    channel = rng.randint(0, 2)
    clip = rng.uniform(220, 248)
    result[:, :, channel] = np.where(result[:, :, channel] > clip, 255, result[:, :, channel])
    return result


def apply_open_lid_scan(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    h, w = arr.shape[:2]
    gradient = np.linspace(0.65, 1.0, h, dtype=np.float32)
    if rng.random() < 0.5:
        gradient = gradient[::-1]
    return arr * gradient[:, None, None]


def apply_screenshot_artifact(arr: np.ndarray, rng: random.Random) -> np.ndarray:
    result = arr.copy()
    result[:, :, 0] = np.roll(result[:, :, 0], rng.choice([-1, 1]), axis=1)
    return result


def apply_photocopy_loss(img: Image.Image, rng: random.Random, generations: int = 2) -> Image.Image:
    """VERY MILD photocopy effect - preserves readability."""
    result = img.convert("L")
    for _ in range(min(generations, 2)):
        arr = np.array(result, dtype=np.float32)
        # Much milder thresholding
        threshold = rng.randint(100, 140)
        arr = np.where(arr > threshold, 255, arr * 0.8).astype(np.uint8)
        result = Image.fromarray(arr).filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.1, 0.4)))
    return result.convert("RGB")


def apply_exposure(arr: np.ndarray, ev: float) -> np.ndarray:
    """ev > 0 → over-expose, ev < 0 → under-expose. MILD version."""
    ev = np.clip(ev, -0.6, 0.6)  # Cap exposure adjustment
    factor = 2**ev
    return np.clip(arr * factor, 0, 255)


def apply_dynamic_range_clipping(arr: np.ndarray, low: float = 8, high: float = 248) -> np.ndarray:
    """Mild shadow/highlight clipping."""
    result = arr.copy()
    result[result < low] = low
    result[result > high] = high
    return result


# ── Stage 9: Compression ──────────────────────────────────────────────────────


def apply_jpeg_compression(img: Image.Image, quality: int) -> Image.Image:
    quality = max(quality, 50)  # Don't go too low
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    buf.seek(0)
    return Image.open(buf).copy()


def apply_jpeg_cascade(img: Image.Image, rng: random.Random, n_rounds: int = 2) -> Image.Image:
    result = img
    for _ in range(min(n_rounds, 2)):  # Max 2 rounds
        q = rng.randint(65, 80)
        result = apply_jpeg_compression(result, q)
    return result


# ── Stage 10: Transmission artefacts ─────────────────────────────────────────


def apply_fax_artefact(img: Image.Image, rng: random.Random) -> Image.Image:
    """MILD fax simulation - preserves readability."""
    grey = img.convert("L")
    arr = np.array(grey, dtype=np.float32)

    # Mild thresholding that preserves more detail
    threshold = 140
    binary = np.where(arr > threshold, 255, arr * 0.7 + 50).astype(np.uint8)

    # Very few noise lines
    n_bands = rng.randint(0, 2)
    for _ in range(n_bands):
        y = rng.randint(0, binary.shape[0] - 2)
        noise = np.random.randint(100, 200, (1, binary.shape[1])).astype(np.uint8)
        binary[y : y + 1, :] = np.minimum(binary[y : y + 1, :], noise)

    result_img = Image.fromarray(binary).convert("RGB")

    # Add subtle fax header
    draw = ImageDraw.Draw(result_img)
    header = "FAX"
    draw.rectangle([0, 0, 80, 18], fill=(220, 220, 220))
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 10)
    except Exception:
        font = ImageFont.load_default()
    draw.text((4, 2), header, font=font, fill=(0, 0, 0))
    return result_img


def apply_finger_occlusion(img: Image.Image, rng: random.Random) -> Image.Image:
    """Overlay a semi-transparent finger/thumb shape at a corner."""
    result = img.copy()
    w, h = img.size
    draw = ImageDraw.Draw(result)

    corner = rng.choice(["tl", "tr", "bl", "br"])
    size = rng.randint(30, 80)  # Smaller

    skin = (220, 180, 140)
    if corner == "tl":
        draw.ellipse([0, 0, size, size * 2], fill=skin)
    elif corner == "tr":
        draw.ellipse([w - size, 0, w, size * 2], fill=skin)
    elif corner == "bl":
        draw.ellipse([0, h - size * 2, size, h], fill=skin)
    else:
        draw.ellipse([w - size, h - size * 2, w, h], fill=skin)
    return result


# ── Main AugmentationEngine ───────────────────────────────────────────────────


class AugmentationEngine:
    """
    Applies a configurable, staged augmentation pipeline to a clean
    document image.  Returns (augmented_image, perspective_matrix).

    IMPORTANT: This version prioritizes readability. All transforms are
    designed to be SAFE - they will never corrupt text to the point of
    being unreadable.

    Integrates OpenCV augmentations when cv2 is available for advanced effects.
    """

    # Maximum number of compound augmentation stages
    MAX_COMPOUND_STAGES = 3

    def __init__(self, cfg: dict[str, Any], seed: int = 0):
        self.cfg = cfg.get("augmentation", {})
        self.opencv_cfg = cfg.get("opencv_augmentation", {})
        self.rng = random.Random(seed)
        np.random.seed(seed % (2**31))
        self.cv2_available = CV2_AVAILABLE

    def _cv_enabled(self, key: str) -> bool:
        """Check if an OpenCV augmentation is enabled and should be applied."""
        if not self.cv2_available:
            return False
        if not self.opencv_cfg.get("enabled", True):
            return False
        prob = self.opencv_cfg.get(key, 0.0)
        return self.rng.random() < prob

    def _apply_opencv_aging(self, img: Image.Image, tags: set) -> Image.Image:
        """Apply OpenCV-based aging effects."""
        if not self.cv2_available:
            return img

        import cv2

        arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

        aging_cfg = self.opencv_cfg.get("aging", {})

        # Sepia tone
        if "sepia_tone" in tags or self._cv_enabled("sepia_prob"):
            intensity = aging_cfg.get("sepia_intensity", 0.5)
            arr = cv_aug.apply_sepia_tone(arr, intensity=self.rng.uniform(0.3, intensity))

        # Yellowing (OpenCV version with Perlin noise)
        if "aged_yellowing" in tags or self._cv_enabled("cv_yellowing_prob"):
            intensity = aging_cfg.get("yellowing_intensity", 0.3)
            arr = cv_aug.apply_yellowing_cv(arr, self.rng, intensity=self.rng.uniform(0.1, intensity))

        # Faded ink
        if "faded_ink" in tags or self._cv_enabled("faded_ink_prob"):
            fade = aging_cfg.get("fade_amount", 0.3)
            arr = cv_aug.apply_faded_ink(arr, self.rng, fade_amount=self.rng.uniform(0.1, fade))

        # Uneven aging
        if "uneven_aging" in tags or self._cv_enabled("uneven_aging_prob"):
            intensity = aging_cfg.get("uneven_intensity", 0.4)
            arr = cv_aug.apply_uneven_aging(arr, self.rng, intensity=self.rng.uniform(0.2, intensity))

        # Burnt edges
        if "burnt_edges" in tags or self._cv_enabled("burnt_edges_prob"):
            intensity = aging_cfg.get("burn_intensity", 0.5)
            arr = cv_aug.apply_burnt_edges(arr, self.rng, burn_intensity=self.rng.uniform(0.2, intensity))

        # Sun bleaching
        if "sun_bleached" in tags or self._cv_enabled("sun_bleaching_prob"):
            intensity = aging_cfg.get("bleach_intensity", 0.4)
            arr = cv_aug.apply_sun_bleaching(arr, self.rng, intensity=self.rng.uniform(0.2, intensity))

        result = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
        return Image.fromarray(result)

    def _apply_opencv_liquid_damage(self, img: Image.Image, tags: set) -> Image.Image:
        """Apply OpenCV-based liquid damage effects."""
        if not self.cv2_available:
            return img

        import cv2

        arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

        liquid_cfg = self.opencv_cfg.get("liquid_damage", {})

        # Coffee stain (OpenCV version)
        if "coffee_ring" in tags or self._cv_enabled("cv_coffee_stain_prob"):
            num_stains = liquid_cfg.get("max_stains", 2)
            arr = cv_aug.apply_coffee_stain_cv(arr, self.rng, num_stains=self.rng.randint(1, num_stains))

        # Tea stain
        if "tea_stain" in tags or self._cv_enabled("tea_stain_prob"):
            intensity = liquid_cfg.get("tea_intensity", 0.3)
            arr = cv_aug.apply_tea_stain(arr, self.rng, intensity=self.rng.uniform(0.1, intensity))

        # Water damage with displacement
        if "water_warping" in tags or self._cv_enabled("cv_water_damage_prob"):
            intensity = liquid_cfg.get("water_intensity", 0.4)
            arr = cv_aug.apply_water_damage_cv(arr, self.rng, intensity=self.rng.uniform(0.1, intensity))

        # Ink bleeding
        if "ink_bleed_wet" in tags or self._cv_enabled("cv_ink_bleeding_prob"):
            bleed = liquid_cfg.get("bleed_amount", 2)
            arr = cv_aug.apply_ink_bleeding(arr, self.rng, bleed_amount=self.rng.randint(1, bleed))

        # Tide marks
        if "tide_marks" in tags or self._cv_enabled("tide_marks_prob"):
            num_marks = liquid_cfg.get("max_marks", 2)
            arr = cv_aug.apply_tide_marks(arr, self.rng, num_marks=self.rng.randint(1, num_marks))

        # Droplet marks
        if "rain_droplets" in tags or self._cv_enabled("droplet_marks_prob"):
            num_droplets = liquid_cfg.get("max_droplets", 5)
            arr = cv_aug.apply_droplet_marks(arr, self.rng, num_droplets=self.rng.randint(2, num_droplets))

        result = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
        return Image.fromarray(result)

    def _apply_opencv_physical_damage(self, img: Image.Image, tags: set) -> Image.Image:
        """Apply OpenCV-based physical paper damage effects."""
        if not self.cv2_available:
            return img

        import cv2

        arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

        damage_cfg = self.opencv_cfg.get("physical_damage", {})

        # Creases (OpenCV version with emboss)
        if "embossed_creases" in tags or self._cv_enabled("cv_creases_prob"):
            num_creases = damage_cfg.get("max_creases", 3)
            arr = cv_aug.apply_creases_cv(arr, self.rng, num_creases=self.rng.randint(1, num_creases))

        # Wrinkles (displacement-based)
        if "paper_wrinkles" in tags or self._cv_enabled("cv_wrinkles_prob"):
            intensity = damage_cfg.get("wrinkle_intensity", 0.3)
            arr = cv_aug.apply_wrinkles_cv(arr, self.rng, intensity=self.rng.uniform(0.1, intensity))

        # Torn edges
        if "torn_paper" in tags or self._cv_enabled("torn_edges_prob"):
            edge = self.rng.choice(["right", "left", "bottom", "top"])
            arr = cv_aug.apply_torn_edges_cv(arr, self.rng, edge=edge)

        # Scratches
        if "paper_scratches" in tags or self._cv_enabled("scratches_prob"):
            num_scratches = damage_cfg.get("max_scratches", 5)
            arr = cv_aug.apply_scratches(arr, self.rng, num_scratches=self.rng.randint(2, num_scratches))

        # Tape marks
        if "tape_residue" in tags or self._cv_enabled("tape_marks_prob"):
            arr = cv_aug.apply_tape_marks(arr, self.rng)

        # Staple marks
        if "staple_rust" in tags or self._cv_enabled("staple_marks_prob"):
            corner = self.rng.choice(["top_left", "top_right", "bottom_left"])
            arr = cv_aug.apply_staple_marks(arr, self.rng, corner=corner)

        result = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
        return Image.fromarray(result)

    def _apply_opencv_dirt_environmental(self, img: Image.Image, tags: set) -> Image.Image:
        """Apply OpenCV-based dirt and environmental effects."""
        if not self.cv2_available:
            return img

        import cv2

        arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

        dirt_cfg = self.opencv_cfg.get("dirt_environmental", {})

        # Dust particles
        if "dusty_surface" in tags or self._cv_enabled("cv_dust_prob"):
            density = dirt_cfg.get("dust_density", 0.002)
            arr = cv_aug.apply_dust_cv(arr, self.rng, density=self.rng.uniform(0.0005, density))

        # Fingerprints
        if "fingerprint_smudge" in tags or self._cv_enabled("fingerprints_prob"):
            num_prints = dirt_cfg.get("max_fingerprints", 2)
            arr = cv_aug.apply_fingerprints(arr, self.rng, num_prints=self.rng.randint(1, num_prints))

        # Smoke residue
        if "smoke_damage" in tags or self._cv_enabled("smoke_residue_prob"):
            intensity = dirt_cfg.get("smoke_intensity", 0.3)
            arr = cv_aug.apply_smoke_residue(arr, self.rng, intensity=self.rng.uniform(0.1, intensity))

        # Rust transfer
        if "rust_marks" in tags or self._cv_enabled("rust_transfer_prob"):
            num_spots = dirt_cfg.get("max_rust_spots", 3)
            arr = cv_aug.apply_rust_transfer(arr, self.rng, num_spots=self.rng.randint(1, num_spots))

        result = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
        return Image.fromarray(result)

    def _apply_opencv_scanning_artifacts(self, img: Image.Image, tags: set) -> Image.Image:
        """Apply OpenCV-based scanning/printing artifacts."""
        if not self.cv2_available:
            return img

        import cv2

        arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

        scan_cfg = self.opencv_cfg.get("scanning_artifacts", {})

        # Scanner noise
        if "scanner_artifacts" in tags or self._cv_enabled("cv_scanner_noise_prob"):
            intensity = scan_cfg.get("noise_intensity", 0.05)
            arr = cv_aug.apply_scanner_noise(arr, self.rng, intensity=self.rng.uniform(0.02, intensity))

        # Vertical banding
        if "sensor_banding" in tags or self._cv_enabled("vertical_banding_prob"):
            num_bands = scan_cfg.get("num_bands", 5)
            arr = cv_aug.apply_vertical_banding(arr, self.rng, num_bands=self.rng.randint(3, num_bands))

        # Salt and pepper noise
        if "salt_pepper" in tags or self._cv_enabled("salt_pepper_prob"):
            density = scan_cfg.get("sp_density", 0.005)
            arr = cv_aug.apply_salt_pepper_noise(arr, self.rng, density=self.rng.uniform(0.001, density))

        # Double scan ghost
        if "double_scan" in tags or self._cv_enabled("double_scan_prob"):
            offset = scan_cfg.get("ghost_offset", 5)
            arr = cv_aug.apply_double_scan(arr, self.rng, offset=self.rng.randint(2, offset))

        # Uneven illumination
        if "uneven_lighting" in tags or self._cv_enabled("uneven_illumination_prob"):
            intensity = scan_cfg.get("illumination_intensity", 0.3)
            arr = cv_aug.apply_uneven_illumination(arr, self.rng, intensity=self.rng.uniform(0.1, intensity))

        result = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
        return Image.fromarray(result)

    def _apply_opencv_geometric(self, img: Image.Image, tags: set) -> tuple[Image.Image, np.ndarray]:
        """Apply OpenCV-based geometric distortions."""
        H = np.eye(3, dtype=np.float32)
        if not self.cv2_available:
            return img, H

        import cv2

        arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

        geo_cfg = self.opencv_cfg.get("geometric", {})

        # Perspective warp (OpenCV version)
        if "cv_perspective" in tags or self._cv_enabled("cv_perspective_prob"):
            magnitude = geo_cfg.get("perspective_magnitude", 0.1)
            arr, H = cv_aug.apply_perspective_warp_cv(arr, self.rng, magnitude=self.rng.uniform(0.03, magnitude))

        # Barrel distortion (OpenCV version)
        if "lens_barrel" in tags or self._cv_enabled("cv_barrel_prob"):
            k = geo_cfg.get("barrel_k", 0.1)
            arr = cv_aug.apply_barrel_distortion_cv(arr, self.rng, k=self.rng.uniform(0.02, k))

        # Pincushion distortion
        if "lens_pincushion" in tags or self._cv_enabled("pincushion_prob"):
            k = geo_cfg.get("pincushion_k", 0.1)
            arr = cv_aug.apply_pincushion_distortion(arr, self.rng, k=self.rng.uniform(0.02, k))

        # Wave distortion
        if "wave_distortion" in tags or self._cv_enabled("wave_distortion_prob"):
            amplitude = geo_cfg.get("wave_amplitude", 5)
            frequency = geo_cfg.get("wave_frequency", 0.02)
            arr = cv_aug.apply_wave_distortion(arr, self.rng, amplitude=amplitude, frequency=frequency)

        result = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
        return Image.fromarray(result), H

    def _apply_opencv_texture(self, img: Image.Image, tags: set) -> Image.Image:
        """Apply OpenCV-based texture effects."""
        if not self.cv2_available:
            return img

        import cv2

        arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

        texture_cfg = self.opencv_cfg.get("texture", {})

        # Paper grain
        if "paper_grain" in tags or self._cv_enabled("paper_grain_prob"):
            intensity = texture_cfg.get("grain_intensity", 0.1)
            arr = cv_aug.apply_paper_grain(arr, self.rng, intensity=self.rng.uniform(0.03, intensity))

        # Notebook lines
        if "ruled_notebook" in tags or self._cv_enabled("notebook_lines_prob"):
            spacing = texture_cfg.get("line_spacing", 30)
            arr = cv_aug.apply_notebook_lines(arr, self.rng, line_spacing=self.rng.randint(20, spacing))

        result = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
        return Image.fromarray(result)

    def _apply_opencv_ink_effects(self, img: Image.Image, tags: set) -> Image.Image:
        """Apply OpenCV-based ink/writing effects."""
        if not self.cv2_available:
            return img

        import cv2

        arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

        ink_cfg = self.opencv_cfg.get("ink_effects", {})

        # Broken ink
        if "broken_ink" in tags or self._cv_enabled("broken_ink_prob"):
            prob = ink_cfg.get("break_probability", 0.1)
            arr = cv_aug.apply_broken_ink(arr, self.rng, break_prob=self.rng.uniform(0.03, prob))

        # Pencil smear
        if "pencil_smudge" in tags or self._cv_enabled("pencil_smear_prob"):
            direction = self.rng.choice(["horizontal", "vertical"])
            arr = cv_aug.apply_pencil_smear(arr, self.rng, direction=direction)

        result = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
        return Image.fromarray(result)

    def _apply_opencv_lighting(self, img: Image.Image, tags: set) -> Image.Image:
        """Apply OpenCV-based environmental lighting effects."""
        if not self.cv2_available:
            return img

        import cv2

        arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

        lighting_cfg = self.opencv_cfg.get("lighting", {})

        # Flash reflection
        if "camera_flash" in tags or self._cv_enabled("flash_reflection_prob"):
            intensity = lighting_cfg.get("flash_intensity", 0.5)
            arr = cv_aug.apply_flash_reflection(arr, self.rng, intensity=self.rng.uniform(0.2, intensity))

        # Shadow casting
        if "cast_shadow" in tags or self._cv_enabled("shadow_casting_prob"):
            shadow_type = self.rng.choice(["diagonal", "rectangular"])
            arr = cv_aug.apply_shadow_casting(arr, self.rng, shadow_type=shadow_type)

        # Ambient shift (warm/cool)
        if "warm_lighting" in tags:
            arr = cv_aug.apply_ambient_shift(arr, self.rng, temperature="warm")
        elif "cool_lighting" in tags:
            arr = cv_aug.apply_ambient_shift(arr, self.rng, temperature="cool")
        elif self._cv_enabled("ambient_shift_prob"):
            temp = self.rng.choice(["warm", "cool"])
            arr = cv_aug.apply_ambient_shift(arr, self.rng, temperature=temp)

        # Rural/agricultural environment simulation
        if "rural_environment_dust" in tags or "rural_business_environment" in tags:
            # Add warm dusty cast + grain + slight haze
            arr = cv_aug.apply_ambient_shift(arr, self.rng, temperature="warm")
            arr = cv_aug.apply_dust_cv(arr, self.rng, density=self.rng.uniform(0.002, 0.005))
            # Add slight haze/atmospheric effect
            alpha = self.rng.uniform(0.05, 0.15)
            haze = np.full_like(arr, [200, 190, 170], dtype=np.uint8)  # warm haze
            arr = cv2.addWeighted(arr, 1 - alpha, haze, alpha, 0)

        # Warehouse dim lighting simulation
        if "warehouse_dim_lighting" in tags or "warehouse_environment" in tags or "sodium_warehouse_cast" in tags:
            # Sodium vapor light cast (orange-yellow) + reduced brightness + shadows
            h, w = arr.shape[:2]
            # Sodium cast
            sodium_shift = np.array([25, 10, -30], dtype=np.float32)
            arr_float = arr.astype(np.float32)
            arr_float = np.clip(arr_float + sodium_shift, 0, 255)
            # Reduce brightness (dim warehouse)
            arr_float *= self.rng.uniform(0.65, 0.85)
            # Add uneven illumination (overhead fixtures)
            y_coords = np.linspace(0, 1, h).reshape(-1, 1)
            illumination = 0.7 + 0.3 * np.sin(y_coords * np.pi * self.rng.uniform(2, 4))
            illumination = np.tile(illumination, (1, w))
            arr_float[:, :, 0] *= illumination
            arr_float[:, :, 1] *= illumination
            arr_float[:, :, 2] *= illumination
            arr = np.clip(arr_float, 0, 255).astype(np.uint8)

        result = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
        return Image.fromarray(result)

    def _apply_opencv_camera(self, img: Image.Image, tags: set) -> Image.Image:
        """Apply OpenCV-based camera capture simulation."""
        if not self.cv2_available:
            return img

        import cv2

        arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

        camera_cfg = self.opencv_cfg.get("camera", {})

        # Smartphone capture composite
        if "smartphone_capture" in tags or self._cv_enabled("smartphone_capture_prob"):
            arr = cv_aug.apply_smartphone_capture(arr, self.rng)

        # Chromatic aberration
        if "chromatic_fringing" in tags or self._cv_enabled("chromatic_aberration_prob"):
            shift = camera_cfg.get("aberration_shift", 2)
            arr = cv_aug.apply_chromatic_aberration(arr, self.rng, shift=self.rng.randint(1, shift))

        # Depth blur (tilt-shift)
        if "depth_blur" in tags or self._cv_enabled("depth_blur_prob"):
            focus_y = self.rng.uniform(0.3, 0.7)
            arr = cv_aug.apply_depth_blur(arr, self.rng, focus_y=focus_y)

        # ISO noise
        if "high_iso" in tags or self._cv_enabled("iso_noise_prob"):
            iso_level = camera_cfg.get("iso_level", 1600)
            arr = cv_aug.apply_iso_noise(arr, self.rng, iso_level=self.rng.randint(400, iso_level))

        result = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
        return Image.fromarray(result)

    def _apply_opencv_edge_effects(self, img: Image.Image, tags: set) -> Image.Image:
        """Apply OpenCV-based edge effects."""
        if not self.cv2_available:
            return img

        import cv2

        arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

        edge_cfg = self.opencv_cfg.get("edge_effects", {})

        # Dark edges
        if "dark_border" in tags or self._cv_enabled("dark_edges_prob"):
            intensity = edge_cfg.get("dark_intensity", 0.3)
            arr = cv_aug.apply_dark_edges(arr, self.rng, intensity=self.rng.uniform(0.1, intensity))

        # Feathered borders
        if "faded_edges" in tags or self._cv_enabled("feathered_borders_prob"):
            fade_size = edge_cfg.get("fade_size", 50)
            arr = cv_aug.apply_feathered_borders(arr, self.rng, fade_size=self.rng.randint(20, fade_size))

        result = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
        return Image.fromarray(result)

    def _apply_opencv_ocr_augmentations(self, img: Image.Image, tags: set) -> Image.Image:
        """Apply OpenCV-based OCR-specific augmentations."""
        if not self.cv2_available:
            return img

        import cv2

        arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

        ocr_cfg = self.opencv_cfg.get("ocr_augmentations", {})

        # Character breakage (erosion)
        if "worn_print" in tags or self._cv_enabled("character_breakage_prob"):
            erosion = ocr_cfg.get("erosion_size", 1)
            arr = cv_aug.apply_character_breakage(arr, self.rng, erosion_size=erosion)

        # Character thickening (dilation)
        if "over_inked" in tags or self._cv_enabled("character_thickening_prob"):
            dilation = ocr_cfg.get("dilation_size", 1)
            arr = cv_aug.apply_character_thickening(arr, self.rng, dilation_size=dilation)

        # Random occlusions
        if "random_occlusion" in tags or self._cv_enabled("random_occlusions_prob"):
            num_occl = ocr_cfg.get("max_occlusions", 3)
            arr = cv_aug.apply_random_occlusions(arr, self.rng, num_occlusions=self.rng.randint(1, num_occl))

        # Background bleed
        if "backside_visible" in tags or self._cv_enabled("background_bleed_prob"):
            intensity = ocr_cfg.get("bleed_intensity", 0.15)
            arr = cv_aug.apply_background_bleed(arr, self.rng, intensity=self.rng.uniform(0.05, intensity))

        result = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
        return Image.fromarray(result)

    def _apply_opencv_procedural(self, img: Image.Image, tags: set) -> Image.Image:
        """Apply OpenCV-based advanced procedural effects."""
        if not self.cv2_available:
            return img

        import cv2

        arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

        proc_cfg = self.opencv_cfg.get("procedural", {})

        # Fractal damage
        if "fractal_decay" in tags or self._cv_enabled("fractal_damage_prob"):
            intensity = proc_cfg.get("fractal_intensity", 0.3)
            arr = cv_aug.apply_fractal_damage(arr, self.rng, intensity=self.rng.uniform(0.1, intensity))

        # Crack patterns
        if "aged_cracks" in tags or self._cv_enabled("crack_patterns_prob"):
            num_cracks = proc_cfg.get("max_cracks", 5)
            arr = cv_aug.apply_crack_patterns(arr, self.rng, num_cracks=self.rng.randint(2, num_cracks))

        result = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
        return Image.fromarray(result)

    def _apply_opencv_physical_capture(self, img: Image.Image, tags: set) -> Image.Image:
        """Apply OpenCV-based physical capture simulation effects.

        These simulate real-world capture conditions from Physical Capture Taxonomy:
        - HDR merge ghosting (smartphone)
        - Bokeh/portrait mode blur at edges
        - Open-lid flatbed scan artifacts
        - Typewriter print simulation
        - Plastic sleeve/poly bag effects
        - Condensation under plastic cover
        - Binder/paper clip shadows
        - Fluorescent light flicker banding
        - Newton's rings from lamination
        - Moiré patterns from halftone scanning
        """
        if not self.cv2_available:
            return img

        import cv2

        arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

        capture_cfg = self.opencv_cfg.get("physical_capture", {})

        # HDR ghosting (smartphone HDR merge artifact)
        if "hdr_ghosting" in tags or "midrange_smartphone_hdr" in tags or self._cv_enabled("hdr_ghosting_prob"):
            offset = capture_cfg.get("hdr_ghosting_offset", 3)
            arr = cv_aug.apply_hdr_ghosting(arr, self.rng, offset=self.rng.randint(1, offset))

        # Bokeh edge blur (portrait mode simulation)
        if "portrait_mode_bokeh" in tags or "flagship_oversharpen_bokeh" in tags or self._cv_enabled("bokeh_edge_blur_prob"):
            sigma = capture_cfg.get("bokeh_edge_sigma", 6)
            arr = cv_aug.apply_bokeh_edge_blur(arr, self.rng, edge_sigma=self.rng.uniform(2, sigma))

        # Open-lid flatbed scan (light leak from scanner lid)
        if "open_lid_scan" in tags or "scanner_lid_open" in tags or self._cv_enabled("open_lid_scan_prob"):
            light_side = self.rng.choice(["left", "right", "top", "bottom"])
            arr = cv_aug.apply_open_lid_scan(arr, self.rng, light_side=light_side)

        # Typewriter print simulation
        if "typewriter_print" in tags or "typewriter_ribbon" in tags or self._cv_enabled("typewriter_print_prob"):
            jitter = capture_cfg.get("typewriter_jitter", 2)
            arr = cv_aug.apply_typewriter_print(arr, self.rng, jitter=jitter)

        # Plastic sleeve / poly bag effects
        if "plastic_sleeve_cv" in tags or "poly_bag_storage" in tags or self._cv_enabled("plastic_sleeve_prob"):
            crinkle = capture_cfg.get("plastic_sleeve_crinkle", 0.3)
            tint = self.rng.choice(["none", "blue", "yellow"])
            arr = cv_aug.apply_plastic_sleeve(arr, self.rng, crinkle=crinkle, tint=tint)

        # Condensation under plastic cover
        if "condensation" in tags or "humid_storage" in tags or self._cv_enabled("condensation_prob"):
            num_drops = capture_cfg.get("condensation_drops", 15)
            arr = cv_aug.apply_condensation(arr, self.rng, num_drops=self.rng.randint(5, num_drops))

        # Binder clip / paper clip shadow
        if "binder_clip_shadow" in tags or "paper_clip" in tags or self._cv_enabled("binder_clip_shadow_prob"):
            position = self.rng.choice(["top", "left", "corner"])
            arr = cv_aug.apply_binder_clip_shadow(arr, self.rng, position=position)

        # Fluorescent light flicker banding
        if "fluorescent_flicker" in tags or "tube_light_banding" in tags or self._cv_enabled("fluorescent_flicker_prob"):
            num_bands = capture_cfg.get("fluorescent_bands", 3)
            arr = cv_aug.apply_fluorescent_flicker(arr, self.rng, num_bands=self.rng.randint(1, num_bands))

        # Newton's rings from lamination
        if "newtons_rings" in tags or "lamination_interference" in tags or self._cv_enabled("newtons_rings_prob"):
            num_rings = capture_cfg.get("newtons_rings_count", 2)
            arr = cv_aug.apply_newtons_rings(arr, self.rng, num_rings=self.rng.randint(1, num_rings))

        # Moiré pattern from scanning halftone
        if "moire_halftone" in tags or "halftone_scan" in tags or self._cv_enabled("moire_pattern_prob"):
            frequency = capture_cfg.get("moire_frequency", 0.05)
            angle = capture_cfg.get("moire_angle", 15)
            arr = cv_aug.apply_moire_pattern(arr, self.rng, frequency=frequency, angle=angle)

        # Inkjet head failure (missing print lines / banding)
        if "inkjet_head_failure" in tags or "low_ink_banding" in tags:
            h, w = arr.shape[:2]
            num_failures = self.rng.randint(1, 4)
            for _ in range(num_failures):
                y = self.rng.randint(0, h - 2)
                thickness = self.rng.randint(1, 3)
                # Create horizontal white/faded line (missing ink)
                alpha = self.rng.uniform(0.5, 0.9)  # how faded
                white = np.array([255, 255, 255], dtype=np.uint8)
                for dy in range(thickness):
                    if y + dy < h:
                        arr[y + dy, :] = cv2.addWeighted(arr[y + dy, :], 1 - alpha, np.full((w, 3), white, dtype=np.uint8), alpha, 0)

        # Lamination surface glare (specular reflection on laminated surface)
        if "lamination_surface_glare" in tags or "glossy_specular" in tags:
            h, w = arr.shape[:2]
            # Create elliptical glare spot
            cx = self.rng.randint(w // 4, 3 * w // 4)
            cy = self.rng.randint(h // 4, 3 * h // 4)
            rx = self.rng.randint(w // 8, w // 3)
            ry = self.rng.randint(h // 8, h // 3)
            # Create gradient mask for glare
            Y, X = np.ogrid[:h, :w]
            dist = ((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2
            mask = np.exp(-dist * 2)
            mask = (mask * self.rng.uniform(0.3, 0.7) * 255).astype(np.uint8)
            # Apply white glare
            glare_overlay = np.ones_like(arr) * 255
            mask_3ch = np.stack([mask] * 3, axis=-1)
            arr = cv2.addWeighted(arr, 1.0, glare_overlay, 0, 0)
            arr = np.where(mask_3ch > 20, cv2.addWeighted(arr, 1 - mask_3ch / 255.0, glare_overlay, mask_3ch / 255.0, 0).astype(np.uint8), arr)

        # Condensation fogging (humidity/condensation on lens or surface)
        if "condensation_fogging" in tags or "humid_storage" in tags:
            h, w = arr.shape[:2]
            # Add general fog effect
            fog_intensity = self.rng.uniform(0.1, 0.25)
            fog_color = np.full((h, w, 3), [230, 235, 240], dtype=np.uint8)  # slight blue-white
            arr = cv2.addWeighted(arr, 1 - fog_intensity, fog_color, fog_intensity, 0)
            # Add condensation droplet blur spots
            num_spots = self.rng.randint(3, 8)
            for _ in range(num_spots):
                cx = self.rng.randint(0, w)
                cy = self.rng.randint(0, h)
                r = self.rng.randint(20, 60)
                # Create circular blur mask
                Y, X = np.ogrid[:h, :w]
                dist = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2)
                in_circle = dist < r
                if np.any(in_circle):
                    # Extract region and blur it
                    y1, y2 = max(0, cy - r), min(h, cy + r)
                    x1, x2 = max(0, cx - r), min(w, cx + r)
                    if y2 > y1 and x2 > x1:
                        region = arr[y1:y2, x1:x2].copy()
                        blurred = cv2.GaussianBlur(region, (15, 15), 5)
                        local_dist = dist[y1:y2, x1:x2]
                        local_mask = (local_dist < r).astype(np.float32)
                        local_mask = cv2.GaussianBlur(local_mask, (11, 11), 3)
                        for c in range(3):
                            arr[y1:y2, x1:x2, c] = (region[:, :, c] * (1 - local_mask) + blurred[:, :, c] * local_mask).astype(np.uint8)

        result = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
        return Image.fromarray(result)

    def _should(self, key: str) -> bool:
        prob = self.cfg.get(key, 0.0)
        return self.rng.random() < prob

    def _trace(self, effect_name: str, params: dict, triggered_by: str = None) -> None:
        """Log an augmentation effect to the tracer if available."""
        tracer = get_current_tracer()
        if tracer is None:
            return
        trace_params = dict(params)
        if triggered_by:
            trace_params["triggered_by"] = triggered_by
        tracer.log_augmentation(effect_name, trace_params, applied=True)

    def _trace_opencv(self, effect_name: str, params: dict, triggered_by: str = None) -> None:
        """Log an OpenCV augmentation effect to the tracer if available."""
        tracer = get_current_tracer()
        if tracer is None:
            return
        tracer.log_opencv_effect(effect_name, params, triggered_by=triggered_by)

    def _compound_count(self) -> int:
        """Returns number of compound stages to apply (1-3)."""
        weights = self.cfg.get("compound_weights", [0.50, 0.35, 0.15])
        r = self.rng.random()
        cumulative = 0
        for i, w in enumerate(weights[: self.MAX_COMPOUND_STAGES]):
            cumulative += w
            if r < cumulative:
                return i + 1
        return 1

    def augment(self, img: Image.Image, profile: dict[str, Any] | None = None) -> tuple[Image.Image, np.ndarray]:
        """
        Apply staged augmentations.
        Returns (augmented PIL.Image, 3×3 perspective homography or identity).
        """
        tags = set((profile or {}).get("all_tags", []))

        # Initialize tracer for this augmentation pass
        tracer = get_current_tracer()
        if tracer:
            tracer.set_stage("augmentation")
            tracer.log(
                "augment_start",
                {
                    "enabled": self.cfg.get("enabled", True),
                    "cv2_available": self.cv2_available,
                    "tags_count": len(tags),
                },
                module="augmentation_engine",
            )

        if not self.cfg.get("enabled", True):
            H = np.eye(3, dtype=np.float32)
            if tracer:
                tracer.log("augment_skipped", {"reason": "disabled"}, module="augmentation_engine")
            return img, H

        # Determine how many compound stages
        n_stages = self._compound_count()
        stages_applied = 0

        if tracer:
            tracer.log("compound_stages", {"n_stages": n_stages}, module="augmentation_engine")

        arr = _pil_to_np(img)
        H = np.eye(3, dtype=np.float32)

        # Track applied augmentations for tracing
        applied_effects = []

        # ── Stage 2: Physical document condition ──────────────────────────────
        if stages_applied < n_stages and self._should("yellowing_prob"):
            intensity = self.rng.uniform(0.08, 0.40)
            arr = apply_yellowing(arr, intensity)
            stages_applied += 1
            applied_effects.append(("yellowing", {"intensity": intensity}))
            self._trace("apply_yellowing", {"intensity": round(intensity, 3)}, "prob")

        if self._should("fold_prob") or "fold_lines" in tags:
            n_folds = self.rng.randint(1, 2)
            arr = apply_fold_lines(arr, self.rng, n_folds)
            applied_effects.append(("fold_lines", {"n_folds": n_folds}))
            self._trace("apply_fold_lines", {"n_folds": n_folds}, "fold_lines" if "fold_lines" in tags else "prob")

        if stages_applied < n_stages and (self._should("crumple_prob") or "crumpled" in tags):
            img_tmp = _np_to_pil(arr)
            crumple_intensity = self.rng.uniform(0.08, 0.18)
            img_tmp = apply_crumple(img_tmp, self.rng, intensity=crumple_intensity)
            arr = _pil_to_np(img_tmp)
            stages_applied += 1
            applied_effects.append(("crumple", {"intensity": crumple_intensity}))
            self._trace("apply_crumple", {"intensity": round(crumple_intensity, 3)}, "crumpled" if "crumpled" in tags else "prob")

        if "curled_document" in tags or "shallow_dof_curled" in tags:
            curl_intensity = self.rng.uniform(0.08, 0.15)
            arr = _pil_to_np(apply_curl_warp(_np_to_pil(arr), self.rng, curl_intensity))
            applied_effects.append(("curl_warp", {"intensity": curl_intensity}))
            self._trace("apply_curl_warp", {"intensity": round(curl_intensity, 3)}, "curled_document")

        if "torn_or_punched" in tags:
            arr = _pil_to_np(apply_torn_or_punched_edges(_np_to_pil(arr), self.rng))
            applied_effects.append(("torn_or_punched", {}))
            self._trace("apply_torn_or_punched_edges", {}, "torn_or_punched")

        if self._should("stain_prob") or "stained" in tags:
            stain_type = self.rng.choice(["coffee", "water", "oil"])
            arr = apply_stain(arr, self.rng, stain_type)
            applied_effects.append(("stain", {"type": stain_type}))
            self._trace("apply_stain", {"stain_type": stain_type}, "stained" if "stained" in tags else "prob")

        if "dust_smudge_soot" in tags:
            arr = apply_dust_smudge_soot(arr, self.rng)
            applied_effects.append(("dust_smudge_soot", {}))
            self._trace("apply_dust_smudge_soot", {}, "dust_smudge_soot")

        if "bleed_through" in tags or "carbon_copy" in tags:
            arr = apply_bleed_through(arr, self.rng)
            applied_effects.append(("bleed_through", {}))
            self._trace("apply_bleed_through", {}, "bleed_through/carbon_copy")

        if "low_ink_banding" in tags:
            arr = apply_low_ink_banding(arr, self.rng)
            applied_effects.append(("low_ink_banding", {}))
            self._trace("apply_low_ink_banding", {}, "low_ink_banding")
        if "inkjet_smear" in tags:
            arr = apply_ink_smear(arr, self.rng)
            applied_effects.append(("inkjet_smear", {}))
            self._trace("apply_ink_smear", {}, "inkjet_smear")
        if "toner_density_variation" in tags:
            arr = apply_toner_variation(arr, self.rng)
            applied_effects.append(("toner_variation", {}))
            self._trace("apply_toner_variation", {}, "toner_density_variation")
        if "dot_matrix_print" in tags or "typewriter_print" in tags:
            arr = apply_dot_matrix_effect(arr, self.rng)
            applied_effects.append(("dot_matrix_effect", {}))
            self._trace("apply_dot_matrix_effect", {}, "dot_matrix_print/typewriter_print")

        if self._should("thermal_fade_prob") or "thermal_fade" in tags:
            direction = self.rng.choice(["bottom", "top", "all"])
            arr = apply_thermal_fade(arr, self.rng, direction)
            applied_effects.append(("thermal_fade", {"direction": direction}))
            self._trace("apply_thermal_fade", {"direction": direction}, "thermal_fade" if "thermal_fade" in tags else "prob")

        # Water/mould damage (aged documents, monsoon storage)
        if "water_mould_damage" in tags or "monsoon_effect" in tags:
            arr = apply_water_mould_damage(arr, self.rng)
            applied_effects.append(("water_mould_damage", {}))
            self._trace("apply_water_mould_damage", {}, "water_mould_damage/monsoon_effect")

        # Ink diffusion (humidity effects)
        if "monsoon_effect" in tags:
            try:
                arr = apply_ink_diffusion(arr, self.rng)
                applied_effects.append(("ink_diffusion", {}))
                self._trace("apply_ink_diffusion", {}, "monsoon_effect")
            except ImportError:
                pass  # scipy not available, skip

        # ── OpenCV Physical Condition Augmentations ──────────────────────────
        img = _np_to_pil(arr)

        # Aging effects (sepia, yellowing, faded ink, uneven aging, burnt edges, sun bleaching)
        if self.opencv_cfg.get("aging", {}).get("enabled", True):
            img = self._apply_opencv_aging(img, tags)

        # Liquid damage (coffee, tea, water damage, ink bleeding, tide marks, droplets)
        if self.opencv_cfg.get("liquid_damage", {}).get("enabled", True):
            img = self._apply_opencv_liquid_damage(img, tags)

        # Physical damage (creases, wrinkles, torn edges, scratches, tape, staples)
        if self.opencv_cfg.get("physical_damage", {}).get("enabled", True):
            img = self._apply_opencv_physical_damage(img, tags)

        # Dirt and environmental (dust, fingerprints, smoke, rust)
        if self.opencv_cfg.get("dirt_environmental", {}).get("enabled", True):
            img = self._apply_opencv_dirt_environmental(img, tags)

        # Texture effects (paper grain, notebook lines)
        if self.opencv_cfg.get("texture", {}).get("enabled", True):
            img = self._apply_opencv_texture(img, tags)

        # Ink effects (broken ink, pencil smear)
        if self.opencv_cfg.get("ink_effects", {}).get("enabled", True):
            img = self._apply_opencv_ink_effects(img, tags)

        # Procedural effects (fractal damage, crack patterns)
        if self.opencv_cfg.get("procedural", {}).get("enabled", True):
            img = self._apply_opencv_procedural(img, tags)

        arr = _pil_to_np(img)

        # ── Stage 3: Handwriting / annotation ────────────────────────────────
        img = _np_to_pil(arr)

        if self._should("stamp_prob") or "signature_stamp_blocks" in tags:
            stamp = self.rng.choice(["PAID", "RECEIVED", "APPROVED", "CANCELLED"])
            img = apply_stamp(img, self.rng, stamp)

        if self._should("handwritten_correction_prob") or "handwritten_correction" in tags:
            img = apply_handwritten_correction(img, self.rng)

        if self._should("margin_annotation_prob") or "margin_annotation" in tags:
            img = apply_margin_annotation(img, self.rng)

        if self._should("signature_prob") or "signature_overflow" in tags:
            img = apply_signature(img, self.rng)

        arr = _pil_to_np(img)

        # ── Stage 4: Encapsulation ────────────────────────────────────────────
        if self.rng.random() < 0.03 or "laminated_bubbles" in tags:
            arr = apply_lamination_bubbles(arr, self.rng)
            arr = apply_lamination_scratches(arr, self.rng)
        if "plastic_sleeve" in tags:
            arr = apply_plastic_sleeve(arr, self.rng)

        # ── Stage 6: Lighting ─────────────────────────────────────────────────
        if self._should("color_cast_prob") or "sodium_warehouse_cast" in tags or "awb_failure" in tags:
            arr = apply_color_cast(arr, self.rng)
            stages_applied += 1
        if "mixed_light_gradient" in tags:
            arr = apply_gradient_color_cast(arr, self.rng)
        if "fluorescent_banding" in tags:
            arr = apply_fluorescent_banding(arr, self.rng)

        if self._should("glare_prob") or "direct_sunlight_glare" in tags or "glossy_specular" in tags:
            arr = apply_glare(arr, self.rng)

        if self._should("shadow_prob") or "venetian_shadow" in tags or "binder_clip_shadow" in tags:
            arr = apply_shadow_band(arr, self.rng)
        if "venetian_shadow" in tags:
            arr = apply_venetian_shadow(arr, self.rng)
        if "phone_ring_reflection" in tags:
            arr = apply_phone_ring_reflection(arr, self.rng)

        # Brightness / contrast (conservative range)
        b_range = self.cfg.get("brightness_range", [0.80, 1.20])
        c_range = self.cfg.get("contrast_range", [0.85, 1.15])
        brightness = self.rng.uniform(*b_range)
        contrast = self.rng.uniform(*c_range)
        img = _np_to_pil(arr)
        img = apply_brightness_contrast(img, brightness, contrast)
        arr = _pil_to_np(img)

        # Vignette (only if brightness is reasonable)
        if self.rng.random() < 0.08 and brightness >= 0.85:
            arr = apply_vignette(arr, self.rng)

        # ── OpenCV Lighting Effects ───────────────────────────────────────────
        img = _np_to_pil(arr)
        if self.opencv_cfg.get("lighting", {}).get("enabled", True):
            img = self._apply_opencv_lighting(img, tags)
        arr = _pil_to_np(img)

        # ── Stage 7: Camera optics ────────────────────────────────────────────
        img = _np_to_pil(arr)

        if "midrange_smartphone_hdr" in tags:
            img = apply_hdr_ghost(img, self.rng)
        if "flagship_oversharpen_bokeh" in tags:
            img = img.filter(ImageFilter.UnsharpMask(radius=1.2, percent=100, threshold=3))
            img = apply_radial_edge_blur(img, self.rng)

        # Perspective warp (conservative magnitude)
        mag = self.cfg.get("perspective_magnitude", 0.08)
        if "non_perpendicular_angle" in tags or "ultrawide_lens_distortion" in tags:
            mag = min(mag * 1.3, 0.12)
        actual_mag = mag * self.rng.uniform(0.2, 1.0)
        img, H = apply_perspective_warp(img, self.rng, actual_mag)
        stages_applied += 1
        arr = _pil_to_np(img)

        if self._should("barrel_distortion_prob") or "budget_smartphone" in tags:
            img = _np_to_pil(arr)
            k1 = self.rng.uniform(0.015, 0.045)
            img = apply_barrel_distortion(img, self.rng, k1)
            arr = _pil_to_np(img)

        # Blur (conservative)
        if self._should("blur_prob") and "missed_focus" not in tags:
            sigma_range = self.cfg.get("blur_sigma", [0.2, 0.8])
            sigma = self.rng.uniform(*sigma_range)
            img = _np_to_pil(arr)
            img = apply_gaussian_blur(img, sigma)
            arr = _pil_to_np(img)

        # Motion blur (very conservative)
        if self._should("motion_blur_prob") and stages_applied < n_stages:
            length = self.rng.randint(3, 6)
            angle = self.rng.uniform(0, 360)
            arr = apply_motion_blur(arr, length, angle)
            stages_applied += 1

        # ── OpenCV Geometric Distortions ──────────────────────────────────────
        img = _np_to_pil(arr)
        if self.opencv_cfg.get("geometric", {}).get("enabled", True):
            img, H_cv = self._apply_opencv_geometric(img, tags)
            # Combine homographies if OpenCV applied one
            if not np.allclose(H_cv, np.eye(3)):
                H = H_cv @ H
        arr = _pil_to_np(img)

        # ── OpenCV Camera Effects ─────────────────────────────────────────────
        img = _np_to_pil(arr)
        if self.opencv_cfg.get("camera", {}).get("enabled", True):
            img = self._apply_opencv_camera(img, tags)
        arr = _pil_to_np(img)

        # ── OpenCV Physical Capture Simulation ────────────────────────────────
        # HDR ghosting, bokeh blur, open-lid scan, typewriter, plastic sleeve,
        # condensation, clip shadow, fluorescent flicker, Newton's rings, moiré
        img = _np_to_pil(arr)
        if self.opencv_cfg.get("physical_capture", {}).get("enabled", True):
            img = self._apply_opencv_physical_capture(img, tags)
        arr = _pil_to_np(img)

        # ── Stage 8: Sensor ───────────────────────────────────────────────────
        if self._should("noise_prob") or "budget_smartphone" in tags:
            sigma_range = self.cfg.get("noise_sigma", [2, 10])
            sigma = self.rng.uniform(*sigma_range)
            if "candlelight_low_light" in tags:
                sigma = max(sigma, self.rng.uniform(8, 12))
            elif "budget_smartphone" in tags:
                sigma = max(sigma, self.rng.uniform(6, 10))
            arr = apply_gaussian_noise(arr, sigma)

        # Exposure (conservative)
        ev = self.rng.gauss(0, 0.2)
        if "overexposed" in tags:
            ev += self.rng.uniform(0.2, 0.5)
        if "underexposed" in tags or "candlelight_low_light" in tags:
            ev -= self.rng.uniform(0.2, 0.45)
        ev = max(-0.6, min(0.6, ev))
        if abs(ev) > 0.12:
            arr = apply_exposure(arr, ev)

        if "channel_clipping" in tags:
            arr = apply_channel_clipping(arr, self.rng)
        if "scanner_lines" in tags:
            arr = apply_scan_lines(arr, self.rng)
        if "moire_pattern" in tags:
            arr = apply_moire(arr, self.rng)
        if "open_lid_scan" in tags:
            arr = apply_open_lid_scan(arr, self.rng)
        if "screenshot_artifact" in tags:
            arr = apply_screenshot_artifact(arr, self.rng)

        arr = apply_dynamic_range_clipping(arr, low=8, high=248)

        # ── OpenCV Scanning/Printing Artifacts ────────────────────────────────
        img = _np_to_pil(arr)
        if self.opencv_cfg.get("scanning_artifacts", {}).get("enabled", True):
            img = self._apply_opencv_scanning_artifacts(img, tags)
        arr = _pil_to_np(img)

        # ── OpenCV Edge Effects ───────────────────────────────────────────────
        img = _np_to_pil(arr)
        if self.opencv_cfg.get("edge_effects", {}).get("enabled", True):
            img = self._apply_opencv_edge_effects(img, tags)
        arr = _pil_to_np(img)

        # ── OpenCV OCR Augmentations ──────────────────────────────────────────
        img = _np_to_pil(arr)
        if self.opencv_cfg.get("ocr_augmentations", {}).get("enabled", True):
            img = self._apply_opencv_ocr_augmentations(img, tags)
        arr = _pil_to_np(img)

        # ── Stage 9: Compression ──────────────────────────────────────────────
        img = _np_to_pil(arr)

        # Skip destructive photocopy if already heavily augmented
        if "photocopy_generation_loss" in tags and stages_applied < 2:
            img = apply_photocopy_loss(img, self.rng, generations=1)

        if self._should("jpeg_cascade_prob") or "whatsapp_compression_cascade" in tags:
            img = apply_jpeg_cascade(img, self.rng, n_rounds=2)
        else:
            # Use budget phone quality range for budget_smartphone or sensor_budget_tier tags
            if "budget_smartphone" in tags or "sensor_budget_tier" in tags:
                q_range = self.cfg.get("jpeg_quality_budget", [30, 50])
            else:
                q_range = self.cfg.get("jpeg_quality_normal", self.cfg.get("jpeg_quality", [55, 95]))
            quality = self.rng.randint(*q_range)
            img = apply_jpeg_compression(img, quality)

        # ── Stage 10: Transmission ────────────────────────────────────────────
        # Skip fax if too many augmentations already applied
        if "fax_transmission" in tags and stages_applied < 2:
            img = apply_fax_artefact(img, self.rng)

        if self._should("finger_occlusion_prob") or "finger_occlusion" in tags:
            img = apply_finger_occlusion(img, self.rng)
            applied_effects.append(("finger_occlusion", {}))
            self._trace("apply_finger_occlusion", {}, "finger_occlusion" if "finger_occlusion" in tags else "prob")

        # Final trace summary
        if tracer:
            tracer.log(
                "augment_complete",
                {
                    "stages_applied": stages_applied,
                    "total_effects": len(applied_effects),
                    "effects_list": [e[0] for e in applied_effects],
                    "has_perspective": not np.allclose(H, np.eye(3)),
                },
                module="augmentation_engine",
                result="success",
            )

        return img, H
