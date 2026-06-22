"""
opencv_augmentations.py
-----------------------
Comprehensive OpenCV-based augmentation library for realistic document effects.

All effects are implemented using OpenCV + NumPy for maximum compatibility and
performance. Each function is designed to be composable and configurable.

Categories:
1. Aging/Old Paper Effects
2. Liquid Damage Effects
3. Physical Paper Damage
4. Dirt/Environmental Effects
5. Printing/Scanning Artifacts
6. Geometric Distortions
7. Texture Enhancements
8. Ink & Writing Effects
9. Environmental Lighting Effects
10. Camera Capture Simulation
11. Edge-Based Effects
12. OCR-Specific Augmentations
13. Advanced Procedural Effects
"""

from __future__ import annotations

import math
import random
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

# Type aliases
Image = np.ndarray
RNG = random.Random


# =============================================================================
# 1. AGING / OLD PAPER EFFECTS
# =============================================================================


def apply_sepia_tone(img: Image, intensity: float = 0.8) -> Image:
    """Apply classic sepia/vintage tone to document."""
    sepia_matrix = np.array(
        [
            [0.393 + 0.607 * (1 - intensity), 0.769 - 0.769 * (1 - intensity), 0.189 - 0.189 * (1 - intensity)],
            [0.349 - 0.349 * (1 - intensity), 0.686 + 0.314 * (1 - intensity), 0.168 - 0.168 * (1 - intensity)],
            [0.272 - 0.272 * (1 - intensity), 0.534 - 0.534 * (1 - intensity), 0.131 + 0.869 * (1 - intensity)],
        ]
    )

    result = cv2.transform(img, sepia_matrix)
    return np.clip(result, 0, 255).astype(np.uint8)


def apply_yellowing_cv(img: Image, rng: RNG, intensity: float = 0.3) -> Image:
    """Simulate oxidized/aged paper yellowing using OpenCV."""
    h, w = img.shape[:2]

    # Create uneven yellow tint using Perlin-like noise
    noise = generate_perlin_noise(h, w, rng, scale=0.02)
    noise = (noise * 0.5 + 0.5) * intensity

    # Yellow tint color
    yellow_tint = np.array([240, 230, 180], dtype=np.float32)

    result = img.astype(np.float32)
    for c in range(3):
        result[:, :, c] = result[:, :, c] * (1 - noise) + yellow_tint[c] * noise

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_faded_ink(img: Image, rng: RNG, fade_amount: float = 0.3) -> Image:
    """Simulate text becoming partially erased/faded."""
    h, w = img.shape[:2]

    # Detect dark regions (text/ink)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img
    _, text_mask = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY_INV)

    # Create uneven fade pattern
    fade_noise = generate_perlin_noise(h, w, rng, scale=0.05)
    fade_noise = np.clip(fade_noise * 0.5 + 0.5, 0, 1) * fade_amount

    # Apply fade only to text regions
    text_mask_norm = text_mask.astype(np.float32) / 255.0
    fade_map = fade_noise * text_mask_norm

    result = img.astype(np.float32)
    result = result + (255 - result) * fade_map[:, :, np.newaxis]

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_uneven_aging(img: Image, rng: RNG, intensity: float = 0.4) -> Image:
    """Apply uneven aging - some areas older than others."""
    h, w = img.shape[:2]

    # Multi-scale noise for organic aging pattern
    noise1 = generate_perlin_noise(h, w, rng, scale=0.01)
    noise2 = generate_perlin_noise(h, w, rng, scale=0.03)
    combined = (noise1 * 0.6 + noise2 * 0.4) * 0.5 + 0.5

    # Create aging effect (yellowing + slight darkening)
    aging_map = (combined * intensity)[:, :, np.newaxis]

    # Aged color (warm brown-yellow)
    aged_color = np.array([220, 200, 160], dtype=np.float32)

    result = img.astype(np.float32)
    result = result * (1 - aging_map * 0.3) + aged_color * aging_map * 0.3

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_burnt_edges(img: Image, rng: RNG, burn_intensity: float = 0.5) -> Image:
    """Simulate burnt/charred paper edges."""
    h, w = img.shape[:2]

    # Create edge distance map
    edge_dist = np.zeros((h, w), dtype=np.float32)
    for y in range(h):
        for x in range(w):
            dist = min(x, y, w - 1 - x, h - 1 - y)
            edge_dist[y, x] = dist

    # Normalize and add noise for irregular burn pattern
    max_dist = min(h, w) * 0.15
    edge_dist = np.clip(edge_dist / max_dist, 0, 1)

    noise = generate_perlin_noise(h, w, rng, scale=0.1)
    edge_dist = edge_dist + noise * 0.2
    edge_dist = np.clip(edge_dist, 0, 1)

    # Create burn gradient (dark brown to black)
    burn_mask = (1 - edge_dist) * burn_intensity
    burn_mask = burn_mask[:, :, np.newaxis]

    burn_color = np.array([30, 20, 10], dtype=np.float32)

    result = img.astype(np.float32)
    result = result * (1 - burn_mask) + burn_color * burn_mask

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_sun_bleaching(img: Image, rng: RNG, intensity: float = 0.4) -> Image:
    """Simulate sun bleaching - center faded due to sunlight exposure."""
    h, w = img.shape[:2]
    cy, cx = h // 2, w // 2

    # Create radial gradient from center
    y, x = np.ogrid[:h, :w]
    dist = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
    max_dist = np.sqrt(cx**2 + cy**2)

    # Inverse - center is more bleached
    bleach_map = 1 - (dist / max_dist)
    bleach_map = np.clip(bleach_map * intensity, 0, 1)

    # Add slight randomness
    noise = generate_perlin_noise(h, w, rng, scale=0.05) * 0.1
    bleach_map = np.clip(bleach_map + noise, 0, 1)

    result = img.astype(np.float32)
    # Increase brightness and reduce saturation in bleached areas
    hsv = cv2.cvtColor(result.astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 1] = hsv[:, :, 1] * (1 - bleach_map * 0.5)  # Reduce saturation
    hsv[:, :, 2] = np.clip(hsv[:, :, 2] + bleach_map * 50, 0, 255)  # Increase value

    result = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
    return result


# =============================================================================
# 2. LIQUID DAMAGE EFFECTS
# =============================================================================


def apply_coffee_stain_cv(img: Image, rng: RNG, num_stains: int = 1) -> Image:
    """Apply realistic coffee ring stains using OpenCV."""
    result = img.copy().astype(np.float32)
    h, w = img.shape[:2]

    for _ in range(num_stains):
        cx = rng.randint(w // 4, 3 * w // 4)
        cy = rng.randint(h // 4, 3 * h // 4)
        radius = rng.randint(40, 120)

        # Create coffee ring effect
        y, x = np.ogrid[:h, :w]
        dist = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)

        # Ring pattern (dark at edges, lighter inside)
        ring_inner = radius * 0.7
        ring_outer = radius * 1.1

        ring_mask = np.zeros((h, w), dtype=np.float32)
        ring_zone = (dist >= ring_inner) & (dist <= ring_outer)
        ring_mask[ring_zone] = 1 - np.abs(dist[ring_zone] - radius * 0.9) / (radius * 0.2)

        # Inner stain (lighter)
        inner_mask = np.zeros((h, w), dtype=np.float32)
        inner_zone = dist < ring_inner
        inner_mask[inner_zone] = 0.3 * (1 - dist[inner_zone] / ring_inner)

        # Combine and add noise
        stain_mask = ring_mask + inner_mask
        noise = generate_perlin_noise(h, w, rng, scale=0.1) * 0.3
        stain_mask = np.clip(stain_mask + noise * stain_mask, 0, 1)

        # Coffee color
        coffee_color = np.array([60, 80, 120], dtype=np.float32)
        alpha = rng.uniform(0.15, 0.35)

        for c in range(3):
            result[:, :, c] = result[:, :, c] * (1 - stain_mask * alpha) + coffee_color[c] * stain_mask * alpha

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_tea_stain(img: Image, rng: RNG, intensity: float = 0.3) -> Image:
    """Apply diffuse tea staining - more spread out than coffee."""
    h, w = img.shape[:2]

    # Create diffuse stain pattern using noise
    stain_noise = generate_perlin_noise(h, w, rng, scale=0.03)
    stain_noise = np.clip(stain_noise * 0.5 + 0.5, 0, 1)

    # Threshold to create patches
    threshold = rng.uniform(0.5, 0.7)
    stain_mask = np.where(stain_noise > threshold, stain_noise - threshold, 0)
    stain_mask = stain_mask / stain_mask.max() if stain_mask.max() > 0 else stain_mask

    # Blur for diffuse edges
    stain_mask = cv2.GaussianBlur(stain_mask.astype(np.float32), (21, 21), 0)

    # Tea color (lighter brown than coffee)
    tea_color = np.array([100, 130, 160], dtype=np.float32)

    result = img.astype(np.float32)
    for c in range(3):
        result[:, :, c] = result[:, :, c] * (1 - stain_mask * intensity) + tea_color[c] * stain_mask * intensity

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_water_damage_cv(img: Image, rng: RNG, intensity: float = 0.4) -> Image:
    """Apply wavy water damage with displacement."""
    h, w = img.shape[:2]

    # Create displacement maps
    noise_x = generate_perlin_noise(h, w, rng, scale=0.02) * intensity * 10
    noise_y = generate_perlin_noise(h, w, rng, scale=0.02) * intensity * 10

    # Create coordinate maps
    map_x = np.zeros((h, w), dtype=np.float32)
    map_y = np.zeros((h, w), dtype=np.float32)

    for y in range(h):
        for x in range(w):
            map_x[y, x] = x + noise_x[y, x]
            map_y[y, x] = y + noise_y[y, x]

    # Apply remap
    result = cv2.remap(img, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    # Add faded patches
    fade_mask = generate_perlin_noise(h, w, rng, scale=0.04)
    fade_mask = np.clip(fade_mask * 0.5 + 0.5, 0, 1) * intensity * 0.3

    result = result.astype(np.float32)
    result = result + (255 - result) * fade_mask[:, :, np.newaxis]

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_ink_bleeding(img: Image, rng: RNG, bleed_amount: int = 2) -> Image:
    """Simulate ink spreading after getting wet."""
    # Detect text regions
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img
    _, text_mask = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY_INV)

    # Dilate text regions
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (bleed_amount * 2 + 1, bleed_amount * 2 + 1))
    dilated_mask = cv2.dilate(text_mask, kernel, iterations=1)

    # Create bleed effect
    bleed_region = dilated_mask.astype(np.float32) / 255.0
    bleed_region = cv2.GaussianBlur(bleed_region, (bleed_amount * 4 + 1, bleed_amount * 4 + 1), 0)

    # Darken bleed regions
    result = img.astype(np.float32)
    darkness = rng.uniform(0.3, 0.6)
    result = result * (1 - bleed_region[:, :, np.newaxis] * darkness)

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_tide_marks(img: Image, rng: RNG, num_marks: int = 2) -> Image:
    """Add drying liquid edge marks (tide marks)."""
    result = img.copy().astype(np.float32)
    h, w = img.shape[:2]

    for _ in range(num_marks):
        # Random ellipse for water edge
        cx = rng.randint(w // 4, 3 * w // 4)
        cy = rng.randint(h // 4, 3 * h // 4)
        ax = rng.randint(60, 150)
        ay = rng.randint(40, 100)
        angle = rng.uniform(0, 180)

        # Create ellipse mask
        mask = np.zeros((h, w), dtype=np.uint8)
        cv2.ellipse(mask, (cx, cy), (ax, ay), angle, 0, 360, 255, -1)

        # Get edge contour
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        edge_mask = np.zeros((h, w), dtype=np.uint8)
        cv2.drawContours(edge_mask, contours, -1, 255, thickness=rng.randint(2, 5))

        # Blur edge slightly
        edge_mask = cv2.GaussianBlur(edge_mask.astype(np.float32), (5, 5), 0) / 255.0

        # Brown tide mark color
        tide_color = np.array([80, 100, 130], dtype=np.float32)
        alpha = rng.uniform(0.2, 0.4)

        for c in range(3):
            result[:, :, c] = result[:, :, c] * (1 - edge_mask * alpha) + tide_color[c] * edge_mask * alpha

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_droplet_marks(img: Image, rng: RNG, num_droplets: int = 5) -> Image:
    """Add water/rain droplet marks with lens distortion effect."""
    result = img.copy()
    h, w = img.shape[:2]

    for _ in range(num_droplets):
        cx = rng.randint(0, w)
        cy = rng.randint(0, h)
        radius = rng.randint(5, 20)

        # Create local lens distortion
        y1 = max(0, cy - radius * 2)
        y2 = min(h, cy + radius * 2)
        x1 = max(0, cx - radius * 2)
        x2 = min(w, cx + radius * 2)

        if y2 - y1 < 4 or x2 - x1 < 4:
            continue

        patch = result[y1:y2, x1:x2].copy()
        ph, pw = patch.shape[:2]

        # Create radial distortion
        map_x = np.zeros((ph, pw), dtype=np.float32)
        map_y = np.zeros((ph, pw), dtype=np.float32)

        pcy, pcx = ph // 2, pw // 2
        for py in range(ph):
            for px in range(pw):
                dx = px - pcx
                dy = py - pcy
                dist = np.sqrt(dx * dx + dy * dy)
                if dist < radius and dist > 0:
                    factor = 1 + 0.3 * (1 - dist / radius)
                    map_x[py, px] = pcx + dx * factor
                    map_y[py, px] = pcy + dy * factor
                else:
                    map_x[py, px] = px
                    map_y[py, px] = py

        distorted = cv2.remap(patch, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        result[y1:y2, x1:x2] = distorted

    return result


# =============================================================================
# 3. PHYSICAL PAPER DAMAGE
# =============================================================================


def apply_creases_cv(img: Image, rng: RNG, num_creases: int = 2) -> Image:
    """Apply fold crease lines with emboss effect."""
    result = img.copy().astype(np.float32)
    h, w = img.shape[:2]

    for _ in range(num_creases):
        # Random line parameters
        if rng.random() < 0.5:
            # Horizontal crease
            y = rng.randint(h // 5, 4 * h // 5)
            thickness = rng.randint(2, 5)

            # Create emboss effect (light on one side, dark on other)
            result[max(0, y - thickness) : y, :] *= rng.uniform(0.85, 0.95)
            result[y : min(h, y + thickness), :] *= rng.uniform(1.05, 1.15)
        else:
            # Vertical crease
            x = rng.randint(w // 5, 4 * w // 5)
            thickness = rng.randint(2, 5)

            result[:, max(0, x - thickness) : x] *= rng.uniform(0.85, 0.95)
            result[:, x : min(w, x + thickness)] *= rng.uniform(1.05, 1.15)

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_wrinkles_cv(img: Image, rng: RNG, intensity: float = 0.3) -> Image:
    """Apply subtle paper wrinkle deformation using displacement."""
    h, w = img.shape[:2]

    # Create sinusoidal displacement
    freq_x = rng.uniform(0.01, 0.03)
    freq_y = rng.uniform(0.01, 0.03)
    phase_x = rng.uniform(0, 2 * np.pi)
    phase_y = rng.uniform(0, 2 * np.pi)

    y_grid, x_grid = np.mgrid[0:h, 0:w].astype(np.float32)

    disp_x = np.sin(y_grid * freq_y + phase_y) * np.sin(x_grid * freq_x + phase_x) * intensity * 5
    disp_y = np.sin(x_grid * freq_x + phase_x) * np.cos(y_grid * freq_y + phase_y) * intensity * 5

    map_x = (x_grid + disp_x).astype(np.float32)
    map_y = (y_grid + disp_y).astype(np.float32)

    result = cv2.remap(img, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    # Add slight shadow variation for 3D effect
    shadow = np.gradient(disp_x, axis=1) + np.gradient(disp_y, axis=0)
    shadow = (shadow / (np.abs(shadow).max() + 1e-6)) * intensity * 20

    result = result.astype(np.float32)
    result = result + shadow[:, :, np.newaxis]

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_torn_edges_cv(img: Image, rng: RNG, edge: str = "right") -> Image:
    """Apply torn/ripped paper edge effect."""
    h, w = img.shape[:2]

    # Generate irregular tear line
    if edge in ["right", "left"]:
        num_points = h // 10
        base_x = w - 30 if edge == "right" else 30
        points = []
        for i in range(num_points + 1):
            y = i * h // num_points
            x = base_x + rng.randint(-20, 20)
            points.append((x, y))
    else:
        num_points = w // 10
        base_y = h - 30 if edge == "bottom" else 30
        points = []
        for i in range(num_points + 1):
            x = i * w // num_points
            y = base_y + rng.randint(-20, 20)
            points.append((x, y))

    # Create mask
    mask = np.ones((h, w), dtype=np.uint8) * 255
    pts = np.array(points, dtype=np.int32)

    if edge == "right":
        fill_pts = np.vstack([pts, [[w, h], [w, 0]]])
    elif edge == "left":
        fill_pts = np.vstack([pts, [[0, h], [0, 0]]])
    elif edge == "bottom":
        fill_pts = np.vstack([pts, [[w, h], [0, h]]])
    else:
        fill_pts = np.vstack([pts, [[w, 0], [0, 0]]])

    cv2.fillPoly(mask, [fill_pts], 0)

    # Apply mask with white background
    result = img.copy()
    result[mask == 0] = [255, 255, 255]

    # Add slight shadow near tear
    shadow_mask = cv2.dilate(255 - mask, np.ones((5, 5), np.uint8), iterations=2)
    shadow_mask = cv2.GaussianBlur(shadow_mask.astype(np.float32), (11, 11), 0) / 255.0
    shadow_mask = shadow_mask * (mask.astype(np.float32) / 255.0)

    result = result.astype(np.float32)
    result = result * (1 - shadow_mask[:, :, np.newaxis] * 0.2)

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_scratches(img: Image, rng: RNG, num_scratches: int = 5) -> Image:
    """Add thin scratch/abrasion lines."""
    result = img.copy()
    h, w = img.shape[:2]

    for _ in range(num_scratches):
        # Random line
        x1 = rng.randint(0, w)
        y1 = rng.randint(0, h)
        length = rng.randint(30, 150)
        angle = rng.uniform(0, 2 * np.pi)

        x2 = int(x1 + length * np.cos(angle))
        y2 = int(y1 + length * np.sin(angle))

        # Light scratch color
        color = (
            rng.randint(200, 240),
            rng.randint(200, 240),
            rng.randint(200, 240),
        )
        thickness = rng.randint(1, 2)

        cv2.line(result, (x1, y1), (x2, y2), color, thickness, cv2.LINE_AA)

    # Slight blur to blend
    return cv2.GaussianBlur(result, (3, 3), 0.5)


def apply_tape_marks(img: Image, rng: RNG) -> Image:
    """Add transparent tape residue marks."""
    result = img.copy().astype(np.float32)
    h, w = img.shape[:2]

    # Random tape rectangle
    tape_w = rng.randint(30, 80)
    tape_h = rng.randint(60, 150)
    tape_x = rng.randint(0, w - tape_w)
    tape_y = rng.randint(0, h - tape_h)

    # Create glossy tape effect
    tape_region = result[tape_y : tape_y + tape_h, tape_x : tape_x + tape_w]

    # Slight brightness increase (glossy)
    tape_region = tape_region * 1.05

    # Add slight yellow tint (old tape)
    tape_region[:, :, 0] *= 0.98
    tape_region[:, :, 1] *= 0.99
    tape_region[:, :, 2] *= 1.02

    result[tape_y : tape_y + tape_h, tape_x : tape_x + tape_w] = tape_region

    # Edge highlight
    cv2.rectangle(result, (tape_x, tape_y), (tape_x + tape_w, tape_y + tape_h), (240, 240, 230), 1)

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_staple_marks(img: Image, rng: RNG, corner: str = "top_left") -> Image:
    """Add staple/rust marks."""
    result = img.copy()
    h, w = img.shape[:2]

    # Position based on corner
    positions = {
        "top_left": (rng.randint(15, 40), rng.randint(15, 40)),
        "top_right": (w - rng.randint(15, 40), rng.randint(15, 40)),
        "bottom_left": (rng.randint(15, 40), h - rng.randint(15, 40)),
    }

    x, y = positions.get(corner, positions["top_left"])

    # Staple shape (two parallel lines)
    staple_color = (80, 90, 100)  # Metal color
    rust_color = (50, 80, 140)  # Rust orange-brown (BGR)

    angle = rng.uniform(-20, 20)
    length = rng.randint(8, 15)
    gap = rng.randint(3, 6)

    # Draw staple lines
    for offset in [-gap // 2, gap // 2]:
        x1 = int(x + offset * np.cos(np.radians(angle + 90)))
        y1 = int(y + offset * np.sin(np.radians(angle + 90)))
        x2 = int(x1 + length * np.cos(np.radians(angle)))
        y2 = int(y1 + length * np.sin(np.radians(angle)))

        cv2.line(result, (x1, y1), (x2, y2), staple_color, 2)

    # Add rust around staple
    rust_mask = np.zeros((h, w), dtype=np.uint8)
    cv2.circle(rust_mask, (x, y), rng.randint(8, 15), 255, -1)
    rust_mask = cv2.GaussianBlur(rust_mask, (7, 7), 0)

    result = result.astype(np.float32)
    rust_alpha = rust_mask.astype(np.float32) / 255.0 * rng.uniform(0.1, 0.3)
    for c in range(3):
        result[:, :, c] = result[:, :, c] * (1 - rust_alpha) + rust_color[c] * rust_alpha

    return np.clip(result, 0, 255).astype(np.uint8)


# =============================================================================
# 4. DIRT / ENVIRONMENTAL EFFECTS
# =============================================================================


def apply_dust_cv(img: Image, rng: RNG, density: float = 0.002) -> Image:
    """Add dust particle speckles."""
    h, w = img.shape[:2]

    # Generate random dust positions
    num_particles = int(h * w * density)

    result = img.copy()
    for _ in range(num_particles):
        x = rng.randint(0, w - 1)
        y = rng.randint(0, h - 1)
        size = rng.randint(1, 3)

        # Gray dust color
        gray = rng.randint(100, 180)
        color = (gray, gray, gray)

        cv2.circle(result, (x, y), size, color, -1)

    return result


def apply_fingerprints(img: Image, rng: RNG, num_prints: int = 2) -> Image:
    """Add fingerprint oil marks."""
    result = img.copy().astype(np.float32)
    h, w = img.shape[:2]

    for _ in range(num_prints):
        # Position
        cx = rng.randint(w // 4, 3 * w // 4)
        cy = rng.randint(h // 4, 3 * h // 4)

        # Create elliptical fingerprint shape
        ax = rng.randint(20, 40)
        ay = rng.randint(30, 50)
        angle = rng.uniform(0, 180)

        mask = np.zeros((h, w), dtype=np.float32)
        cv2.ellipse(mask, (cx, cy), (ax, ay), angle, 0, 360, 1.0, -1)

        # Add ridge pattern using sine waves
        y_grid, x_grid = np.mgrid[0:h, 0:w]
        ridges = np.sin((x_grid * np.cos(np.radians(angle)) + y_grid * np.sin(np.radians(angle))) * 0.3)
        ridges = (ridges + 1) / 2

        fingerprint = mask * ridges * rng.uniform(0.05, 0.15)
        fingerprint = cv2.GaussianBlur(fingerprint, (5, 5), 0)

        # Slight smudge effect (increase brightness slightly)
        result = result + fingerprint[:, :, np.newaxis] * 30

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_smoke_residue(img: Image, rng: RNG, intensity: float = 0.3) -> Image:
    """Add smoke/soot residue at edges."""
    h, w = img.shape[:2]

    # Create edge gradient
    edge_mask = np.zeros((h, w), dtype=np.float32)
    for y in range(h):
        for x in range(w):
            dist = min(x, y, w - 1 - x, h - 1 - y)
            edge_mask[y, x] = 1 - min(1, dist / (min(h, w) * 0.2))

    # Add noise for uneven smoke
    noise = generate_perlin_noise(h, w, rng, scale=0.05)
    edge_mask = edge_mask * (0.5 + noise * 0.5)
    edge_mask = np.clip(edge_mask * intensity, 0, 1)

    # Dark gray smoke color
    smoke_color = np.array([60, 60, 60], dtype=np.float32)

    result = img.astype(np.float32)
    for c in range(3):
        result[:, :, c] = result[:, :, c] * (1 - edge_mask) + smoke_color[c] * edge_mask

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_rust_transfer(img: Image, rng: RNG, num_spots: int = 3) -> Image:
    """Add rust transfer marks from metal contact."""
    result = img.copy().astype(np.float32)
    h, w = img.shape[:2]

    for _ in range(num_spots):
        cx = rng.randint(0, w)
        cy = rng.randint(0, h)
        rx = rng.randint(15, 50)
        ry = rng.randint(10, 35)

        # Create irregular rust blob
        y, x = np.ogrid[:h, :w]
        noise = generate_perlin_noise(h, w, rng, scale=0.1)

        dist = np.sqrt(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2) + noise * 0.3
        rust_mask = np.clip(1 - dist, 0, 1)
        rust_mask = cv2.GaussianBlur(rust_mask.astype(np.float32), (5, 5), 0)

        # Rust color (orange-brown)
        rust_color = np.array([40, 80, 160], dtype=np.float32)
        alpha = rng.uniform(0.3, 0.5)

        for c in range(3):
            result[:, :, c] = result[:, :, c] * (1 - rust_mask * alpha) + rust_color[c] * rust_mask * alpha

    return np.clip(result, 0, 255).astype(np.uint8)


# =============================================================================
# 5. PRINTING / SCANNING ARTIFACTS
# =============================================================================


def apply_scanner_noise(img: Image, rng: RNG, intensity: float = 0.05) -> Image:
    """Add flatbed scanner noise artifacts."""
    result = img.copy().astype(np.float32)
    h, w = img.shape[:2]

    # Gaussian noise
    noise = np.random.normal(0, intensity * 255, img.shape).astype(np.float32)
    result = result + noise

    # Horizontal scan lines
    num_lines = rng.randint(2, 8)
    for _ in range(num_lines):
        y = rng.randint(0, h - 1)
        line_noise = np.random.normal(0, intensity * 100, (1, w, 3))
        result[y : y + 1, :, :] += line_noise

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_vertical_banding(img: Image, rng: RNG, num_bands: int = 5) -> Image:
    """Add vertical intensity bands (sensor inconsistency)."""
    result = img.copy().astype(np.float32)
    h, w = img.shape[:2]

    band_width = w // num_bands

    for i in range(num_bands):
        x1 = i * band_width
        x2 = min((i + 1) * band_width, w)

        # Random intensity variation
        factor = rng.uniform(0.95, 1.05)
        result[:, x1:x2, :] *= factor

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_salt_pepper_noise(img: Image, rng: RNG, density: float = 0.005) -> Image:
    """Add salt and pepper (impulse) noise."""
    result = img.copy()
    h, w = img.shape[:2]

    num_pixels = int(h * w * density)

    # Salt (white)
    for _ in range(num_pixels):
        x = rng.randint(0, w - 1)
        y = rng.randint(0, h - 1)
        result[y, x] = [255, 255, 255]

    # Pepper (black)
    for _ in range(num_pixels):
        x = rng.randint(0, w - 1)
        y = rng.randint(0, h - 1)
        result[y, x] = [0, 0, 0]

    return result


def apply_double_scan(img: Image, rng: RNG, offset: int = 5) -> Image:
    """Add ghost/double scan artifact."""
    result = img.copy().astype(np.float32)

    # Shift and overlay
    shift_x = rng.randint(-offset, offset)
    shift_y = rng.randint(-offset, offset)

    M = np.float32([[1, 0, shift_x], [0, 1, shift_y]])
    h, w = img.shape[:2]
    shifted = cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REFLECT)

    # Blend with low opacity
    alpha = rng.uniform(0.1, 0.25)
    result = result * (1 - alpha) + shifted.astype(np.float32) * alpha

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_uneven_illumination(img: Image, rng: RNG, intensity: float = 0.3) -> Image:
    """Add uneven lighting across document."""
    h, w = img.shape[:2]

    # Create multi-point lighting gradient
    num_lights = rng.randint(1, 3)
    light_map = np.zeros((h, w), dtype=np.float32)

    for _ in range(num_lights):
        lx = rng.randint(0, w)
        ly = rng.randint(0, h)

        y, x = np.ogrid[:h, :w]
        dist = np.sqrt((x - lx) ** 2 + (y - ly) ** 2)
        max_dist = np.sqrt(w**2 + h**2)

        light = 1 - (dist / max_dist)
        light_map = np.maximum(light_map, light)

    # Normalize and apply
    light_map = 0.5 + light_map * 0.5
    light_map = 1 - (1 - light_map) * intensity

    result = img.astype(np.float32)
    result = result * light_map[:, :, np.newaxis]

    return np.clip(result, 0, 255).astype(np.uint8)


# =============================================================================
# 6. GEOMETRIC DISTORTIONS
# =============================================================================


def apply_perspective_warp_cv(img: Image, rng: RNG, magnitude: float = 0.1) -> Tuple[Image, np.ndarray]:
    """Apply perspective warp and return transformation matrix."""
    h, w = img.shape[:2]

    # Source corners
    src_pts = np.float32([[0, 0], [w, 0], [w, h], [0, h]])

    # Perturbed corners
    max_shift = min(h, w) * magnitude
    dst_pts = np.float32(
        [
            [rng.uniform(0, max_shift), rng.uniform(0, max_shift)],
            [w - rng.uniform(0, max_shift), rng.uniform(0, max_shift)],
            [w - rng.uniform(0, max_shift), h - rng.uniform(0, max_shift)],
            [rng.uniform(0, max_shift), h - rng.uniform(0, max_shift)],
        ]
    )

    M = cv2.getPerspectiveTransform(src_pts, dst_pts)
    result = cv2.warpPerspective(img, M, (w, h), borderMode=cv2.BORDER_REFLECT)

    return result, M


def apply_barrel_distortion_cv(img: Image, rng: RNG, k: float = 0.1) -> Image:
    """Apply barrel (lens) distortion."""
    h, w = img.shape[:2]

    # Camera matrix (approximate)
    cx, cy = w / 2, h / 2
    fx = fy = max(w, h)

    camera_matrix = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]], dtype=np.float32)

    # Distortion coefficients [k1, k2, p1, p2, k3]
    k1 = k * rng.uniform(0.5, 1.5)
    k2 = k * rng.uniform(-0.5, 0.5) * 0.1
    dist_coeffs = np.array([k1, k2, 0, 0, 0], dtype=np.float32)

    # Undistort (actually applies distortion when using negative k)
    result = cv2.undistort(img, camera_matrix, dist_coeffs)

    return result


def apply_pincushion_distortion(img: Image, rng: RNG, k: float = 0.1) -> Image:
    """Apply pincushion distortion (inverse of barrel)."""
    return apply_barrel_distortion_cv(img, rng, -k)


def apply_wave_distortion(img: Image, rng: RNG, amplitude: float = 5, frequency: float = 0.02) -> Image:
    """Apply sinusoidal wave distortion."""
    h, w = img.shape[:2]

    map_x = np.zeros((h, w), dtype=np.float32)
    map_y = np.zeros((h, w), dtype=np.float32)

    phase_x = rng.uniform(0, 2 * np.pi)
    phase_y = rng.uniform(0, 2 * np.pi)

    for y in range(h):
        for x in range(w):
            map_x[y, x] = x + amplitude * np.sin(y * frequency + phase_y)
            map_y[y, x] = y + amplitude * np.sin(x * frequency + phase_x)

    result = cv2.remap(img, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return result


# =============================================================================
# 7. TEXTURE ENHANCEMENTS
# =============================================================================


def apply_paper_grain(img: Image, rng: RNG, intensity: float = 0.1) -> Image:
    """Add paper fiber/grain texture."""
    h, w = img.shape[:2]

    # Create directional noise (horizontal fibers)
    noise = np.random.normal(0, 1, (h, w)).astype(np.float32)

    # Stretch horizontally for fiber appearance
    kernel = np.ones((1, 5), np.float32) / 5
    noise = cv2.filter2D(noise, -1, kernel)

    # Add some vertical variation
    noise2 = np.random.normal(0, 0.5, (h, w)).astype(np.float32)
    kernel_v = np.ones((3, 1), np.float32) / 3
    noise2 = cv2.filter2D(noise2, -1, kernel_v)

    combined = noise * 0.7 + noise2 * 0.3
    combined = combined * intensity * 30

    result = img.astype(np.float32) + combined[:, :, np.newaxis]
    return np.clip(result, 0, 255).astype(np.uint8)


def apply_notebook_lines(img: Image, rng: RNG, line_spacing: int = 30) -> Image:
    """Add ruled notebook line texture."""
    result = img.copy()
    h, w = img.shape[:2]

    # Horizontal lines
    line_color = (200, 200, 220)  # Light blue
    start_y = rng.randint(20, line_spacing)

    for y in range(start_y, h, line_spacing):
        cv2.line(result, (0, y), (w, y), line_color, 1)

    # Optional red margin line
    if rng.random() < 0.5:
        margin_x = rng.randint(50, 100)
        cv2.line(result, (margin_x, 0), (margin_x, h), (180, 180, 220), 1)

    return result


# =============================================================================
# 8. INK & WRITING EFFECTS
# =============================================================================


def apply_broken_ink(img: Image, rng: RNG, break_prob: float = 0.1) -> Image:
    """Simulate pen skipping / broken ink."""
    # Detect text regions
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, text_mask = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY_INV)

    # Random erosion
    result = img.copy()
    h, w = img.shape[:2]

    # Create random break mask
    break_mask = np.random.random((h, w)) < break_prob
    break_mask = break_mask.astype(np.uint8) * 255
    break_mask = cv2.dilate(break_mask, np.ones((2, 2), np.uint8))

    # Apply only to text regions
    combined_mask = cv2.bitwise_and(text_mask, break_mask)

    result[combined_mask > 0] = [255, 255, 255]

    return result


def apply_pencil_smear(img: Image, rng: RNG, direction: str = "horizontal") -> Image:
    """Apply graphite smearing effect."""
    # Detect dark regions
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, text_mask = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY_INV)

    # Directional blur on text regions
    if direction == "horizontal":
        kernel = np.zeros((1, 15), np.float32)
        kernel[0, :] = 1 / 15
    else:
        kernel = np.zeros((15, 1), np.float32)
        kernel[:, 0] = 1 / 15

    smeared = cv2.filter2D(img, -1, kernel)

    # Blend based on text mask
    text_mask_3c = np.stack([text_mask] * 3, axis=-1).astype(np.float32) / 255.0
    text_mask_3c = cv2.GaussianBlur(text_mask_3c, (5, 5), 0)

    result = img.astype(np.float32) * (1 - text_mask_3c * 0.3) + smeared.astype(np.float32) * text_mask_3c * 0.3

    return np.clip(result, 0, 255).astype(np.uint8)


# =============================================================================
# 9. ENVIRONMENTAL LIGHTING EFFECTS
# =============================================================================


def apply_flash_reflection(img: Image, rng: RNG, intensity: float = 0.5) -> Image:
    """Add camera flash hotspot."""
    h, w = img.shape[:2]

    # Random position (usually center-ish)
    cx = rng.randint(w // 3, 2 * w // 3)
    cy = rng.randint(h // 3, 2 * h // 3)

    # Create radial gradient
    y, x = np.ogrid[:h, :w]
    dist = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)

    radius = rng.randint(50, 150)
    hotspot = np.clip(1 - dist / radius, 0, 1) ** 2
    hotspot = hotspot * intensity

    result = img.astype(np.float32)
    result = result + hotspot[:, :, np.newaxis] * (255 - result)

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_shadow_casting(img: Image, rng: RNG, shadow_type: str = "diagonal") -> Image:
    """Add shadow from external object."""
    h, w = img.shape[:2]

    shadow_mask = np.ones((h, w), dtype=np.float32)

    if shadow_type == "diagonal":
        # Diagonal shadow line
        angle = rng.uniform(20, 70)
        for y in range(h):
            x_start = int(y * np.tan(np.radians(angle)))
            x_end = min(x_start + rng.randint(30, 80), w)
            if 0 <= x_start < w:
                shadow_mask[y, max(0, x_start) : min(w, x_end)] = rng.uniform(0.6, 0.8)
    else:
        # Rectangular shadow
        sx = rng.randint(0, w // 2)
        sy = rng.randint(0, h // 2)
        sw = rng.randint(w // 4, w // 2)
        sh = rng.randint(h // 4, h // 2)
        shadow_mask[sy : sy + sh, sx : sx + sw] = rng.uniform(0.6, 0.8)

    # Blur shadow edges
    shadow_mask = cv2.GaussianBlur(shadow_mask, (21, 21), 0)

    result = img.astype(np.float32) * shadow_mask[:, :, np.newaxis]
    return np.clip(result, 0, 255).astype(np.uint8)


def apply_ambient_shift(img: Image, rng: RNG, temperature: str = "warm") -> Image:
    """Shift white balance (warm/cool)."""
    result = img.copy().astype(np.float32)

    if temperature == "warm":
        result[:, :, 0] *= rng.uniform(0.9, 0.95)  # Reduce blue
        result[:, :, 2] *= rng.uniform(1.05, 1.15)  # Increase red
    else:
        result[:, :, 0] *= rng.uniform(1.05, 1.15)  # Increase blue
        result[:, :, 2] *= rng.uniform(0.9, 0.95)  # Reduce red

    return np.clip(result, 0, 255).astype(np.uint8)


# =============================================================================
# 10. CAMERA CAPTURE SIMULATION
# =============================================================================


def apply_smartphone_capture(img: Image, rng: RNG) -> Image:
    """Simulate handheld smartphone capture with multiple effects."""
    result = img.copy()

    # Slight perspective
    result, _ = apply_perspective_warp_cv(result, rng, magnitude=0.05)

    # Uneven illumination
    result = apply_uneven_illumination(result, rng, intensity=0.2)

    # Slight blur
    if rng.random() < 0.5:
        result = cv2.GaussianBlur(result, (3, 3), 0.5)

    # Noise
    result = apply_scanner_noise(result, rng, intensity=0.02)

    return result


def apply_hdr_ghosting(img: Image, rng: RNG, offset: int = 3) -> Image:
    """
    Simulate HDR merge ghosting from mid-range smartphone.

    When document moves slightly between HDR frames, characters appear
    with faint double-strokes.
    """
    h, w = img.shape[:2]
    result = img.astype(np.float32)

    # Create shifted "ghost" frames
    shift_x = rng.randint(-offset, offset)
    shift_y = rng.randint(-offset, offset)

    M = np.float32([[1, 0, shift_x], [0, 1, shift_y]])
    shifted = cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REFLECT)

    # Blend ghost at low opacity (simulates misaligned HDR merge)
    ghost_alpha = rng.uniform(0.08, 0.18)
    result = result * (1 - ghost_alpha) + shifted.astype(np.float32) * ghost_alpha

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_bokeh_edge_blur(img: Image, rng: RNG, edge_sigma: float = 6) -> Image:
    """
    Simulate portrait mode bokeh blur at document edges.

    Flagship phones may accidentally apply portrait/depth effect,
    causing edges of document to blur while center stays sharp.
    """
    h, w = img.shape[:2]

    # Create center-weighted mask (edges get blurred)
    cy, cx = h // 2, w // 2
    y, x = np.ogrid[:h, :w]

    # Elliptical focus region
    dist = np.sqrt(((x - cx) / (w * 0.35)) ** 2 + ((y - cy) / (h * 0.35)) ** 2)
    blur_mask = np.clip(dist - 0.8, 0, 1)  # Start blur at 80% from center
    blur_mask = blur_mask**1.5  # Smooth falloff

    # Create blurred version
    blur_radius = int(edge_sigma * 2) * 2 + 1
    blurred = cv2.GaussianBlur(img, (blur_radius, blur_radius), edge_sigma)

    # Blend based on mask
    result = img.astype(np.float32)
    blurred_f = blurred.astype(np.float32)

    for c in range(3):
        result[:, :, c] = result[:, :, c] * (1 - blur_mask) + blurred_f[:, :, c] * blur_mask

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_open_lid_scan(img: Image, rng: RNG, light_side: str = "right") -> Image:
    """
    Simulate flatbed scan with lid not fully closed.

    Ambient light enters from one side, creating uneven illumination
    and a dark region from the partially open lid.
    """
    h, w = img.shape[:2]
    result = img.astype(np.float32)

    # Create gradient from light intrusion
    if light_side == "right":
        gradient = np.linspace(0.95, 1.15, w)
    elif light_side == "left":
        gradient = np.linspace(1.15, 0.95, w)
    elif light_side == "top":
        gradient = np.linspace(1.1, 0.92, h)[:, np.newaxis]
    else:  # bottom
        gradient = np.linspace(0.92, 1.1, h)[:, np.newaxis]

    if light_side in ["right", "left"]:
        result = result * gradient[np.newaxis, :, np.newaxis]
    else:
        result = result * gradient[:, :, np.newaxis]

    # Add shadow from lid edge
    shadow_width = rng.randint(40, 100)
    shadow_intensity = rng.uniform(0.6, 0.85)

    if light_side == "right":
        shadow_region = slice(None), slice(w - shadow_width, w)
    elif light_side == "left":
        shadow_region = slice(None), slice(0, shadow_width)
    elif light_side == "top":
        shadow_region = slice(0, shadow_width), slice(None)
    else:
        shadow_region = slice(h - shadow_width, h), slice(None)

    # Apply gradient shadow
    shadow_grad = np.linspace(1.0, shadow_intensity, shadow_width)
    if light_side in ["right", "bottom"]:
        shadow_grad = shadow_grad[::-1]

    if light_side in ["right", "left"]:
        result[shadow_region] *= shadow_grad[np.newaxis, :, np.newaxis]
    else:
        result[shadow_region] *= shadow_grad[:, np.newaxis, np.newaxis]

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_typewriter_print(img: Image, rng: RNG, jitter: int = 2) -> Image:
    """
    Simulate typewriter printing characteristics.

    Features: monospace alignment, uneven key pressure, slight vertical
    jitter between characters, ribbon wear gradient.
    """
    h, w = img.shape[:2]
    result = img.copy().astype(np.float32)

    # Detect text regions
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, text_mask = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY_INV)

    # Per-column intensity variation (uneven key pressure)
    col_variation = np.random.normal(1.0, 0.08, w)
    col_variation = np.clip(col_variation, 0.7, 1.2)

    # Apply variation to text regions
    text_mask_norm = text_mask.astype(np.float32) / 255.0
    for x in range(w):
        result[:, x, :] = (
            result[:, x, :] * (1 - text_mask_norm[:, x : x + 1] * 0.2) + result[:, x, :] * text_mask_norm[:, x : x + 1] * col_variation[x]
        )

    # Ribbon wear gradient (top to bottom fade)
    ribbon_gradient = np.linspace(1.0, rng.uniform(0.8, 0.95), h)
    for y in range(h):
        if text_mask[y].any():
            result[y, :, :] = result[y, :, :] * ribbon_gradient[y]

    # Add slight vertical displacement noise
    if jitter > 0:
        map_x = np.zeros((h, w), dtype=np.float32)
        map_y = np.zeros((h, w), dtype=np.float32)

        for y in range(h):
            for x in range(w):
                map_x[y, x] = x
                map_y[y, x] = y + np.random.uniform(-jitter * 0.3, jitter * 0.3)

        result = cv2.remap(result.astype(np.uint8), map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        result = result.astype(np.float32)

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_plastic_sleeve(img: Image, rng: RNG, crinkle: float = 0.3, tint: str = "none") -> Image:
    """
    Simulate document inside plastic sleeve or poly bag.

    Creates irregular warp from crinkled plastic, optional color tint,
    and slight haze/glare.
    """
    h, w = img.shape[:2]

    # Irregular warp from crinkled plastic
    if crinkle > 0:
        noise_x = generate_perlin_noise(h, w, rng, scale=0.04) * crinkle * 8
        noise_y = generate_perlin_noise(h, w, rng, scale=0.04) * crinkle * 8

        map_x = np.zeros((h, w), dtype=np.float32)
        map_y = np.zeros((h, w), dtype=np.float32)

        for y in range(h):
            for x in range(w):
                map_x[y, x] = x + noise_x[y, x]
                map_y[y, x] = y + noise_y[y, x]

        result = cv2.remap(img, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    else:
        result = img.copy()

    result = result.astype(np.float32)

    # Color tint from colored plastic
    tint_colors = {
        "green": np.array([0.95, 1.02, 0.95]),
        "yellow": np.array([0.95, 0.98, 1.02]),
        "blue": np.array([1.03, 0.98, 0.96]),
        "pink": np.array([0.97, 0.97, 1.02]),
    }

    if tint in tint_colors:
        result = result * tint_colors[tint][np.newaxis, np.newaxis, :]

    # Slight haze/glare from plastic surface
    haze = rng.uniform(0.03, 0.08)
    result = result * (1 - haze) + 240 * haze

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_condensation(img: Image, rng: RNG, num_drops: int = 15) -> Image:
    """
    Simulate water condensation between document and plastic cover.

    Creates small water droplets with lens distortion effect.
    """
    result = img.copy()
    h, w = img.shape[:2]

    for _ in range(num_drops):
        # Random droplet position
        cx = rng.randint(0, w - 1)
        cy = rng.randint(0, h - 1)
        radius = rng.randint(3, 12)

        # Create local patch for distortion
        x1 = max(0, cx - radius * 2)
        x2 = min(w, cx + radius * 2)
        y1 = max(0, cy - radius * 2)
        y2 = min(h, cy + radius * 2)

        if y2 - y1 < 4 or x2 - x1 < 4:
            continue

        patch = result[y1:y2, x1:x2].copy()
        ph, pw = patch.shape[:2]
        pcx, pcy = pw // 2, ph // 2

        # Create lens distortion map
        map_x = np.zeros((ph, pw), dtype=np.float32)
        map_y = np.zeros((ph, pw), dtype=np.float32)

        for py in range(ph):
            for px in range(pw):
                dx = px - pcx
                dy = py - pcy
                dist = np.sqrt(dx * dx + dy * dy)

                if dist < radius and dist > 0:
                    # Magnification effect (water lens)
                    factor = 1 + 0.25 * (1 - dist / radius) ** 2
                    map_x[py, px] = pcx + dx / factor
                    map_y[py, px] = pcy + dy / factor
                else:
                    map_x[py, px] = px
                    map_y[py, px] = py

        # Apply distortion
        distorted = cv2.remap(patch, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

        # Add slight specular highlight at droplet center
        highlight = np.zeros((ph, pw), dtype=np.float32)
        cv2.circle(highlight, (pcx - radius // 4, pcy - radius // 4), radius // 3, 1.0, -1)
        highlight = cv2.GaussianBlur(highlight, (3, 3), 0)

        distorted = distorted.astype(np.float32)
        distorted = distorted + highlight[:, :, np.newaxis] * 50

        result[y1:y2, x1:x2] = np.clip(distorted, 0, 255).astype(np.uint8)

    return result


def apply_binder_clip_shadow(img: Image, rng: RNG, position: str = "top") -> Image:
    """
    Simulate shadow from binder clip, bulldog clip, or paper clip.

    Creates geometric shadow near document edge.
    """
    h, w = img.shape[:2]
    result = img.astype(np.float32)

    clip_width = rng.randint(40, 80)
    shadow_intensity = rng.uniform(0.5, 0.75)

    # Position clip shadow
    if position == "top":
        cx = rng.randint(w // 4, 3 * w // 4)
        # Triangular shadow from clip
        pts = np.array(
            [[cx - clip_width // 2, 0], [cx + clip_width // 2, 0], [cx + clip_width // 4, clip_width], [cx - clip_width // 4, clip_width]],
            dtype=np.int32,
        )
    elif position == "left":
        cy = rng.randint(h // 4, 3 * h // 4)
        pts = np.array(
            [[0, cy - clip_width // 2], [0, cy + clip_width // 2], [clip_width, cy + clip_width // 4], [clip_width, cy - clip_width // 4]],
            dtype=np.int32,
        )
    else:  # corner
        pts = np.array([[0, 0], [clip_width, 0], [clip_width * 2, clip_width], [0, clip_width * 2]], dtype=np.int32)

    # Create shadow mask
    shadow_mask = np.zeros((h, w), dtype=np.float32)
    cv2.fillPoly(shadow_mask, [pts], 1.0)

    # Blur shadow edges
    shadow_mask = cv2.GaussianBlur(shadow_mask, (15, 15), 0)

    # Apply shadow
    result = result * (1 - shadow_mask[:, :, np.newaxis] * (1 - shadow_intensity))

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_fluorescent_flicker(img: Image, rng: RNG, num_bands: int = 3) -> Image:
    """
    Simulate horizontal banding from fluorescent light flicker.

    When camera shutter speed doesn't sync with AC frequency,
    horizontal dark bands appear in the image.
    """
    h, w = img.shape[:2]
    result = img.astype(np.float32)

    # Create sinusoidal banding pattern
    band_frequency = rng.uniform(0.02, 0.05)  # Bands per pixel
    phase = rng.uniform(0, 2 * np.pi)

    y_coords = np.arange(h)
    band_pattern = 0.5 + 0.5 * np.sin(2 * np.pi * band_frequency * y_coords + phase)

    # Modulate intensity
    intensity = rng.uniform(0.85, 0.95)
    band_pattern = intensity + (1 - intensity) * band_pattern

    # Apply banding
    result = result * band_pattern[:, np.newaxis, np.newaxis]

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_newtons_rings(img: Image, rng: RNG, num_rings: int = 2) -> Image:
    """
    Simulate Newton's rings interference pattern from lamination.

    Creates rainbow-colored concentric ring patterns where laminate
    contacts document unevenly.
    """
    h, w = img.shape[:2]
    result = img.astype(np.float32)

    for _ in range(num_rings):
        # Random center for each ring pattern
        cx = rng.randint(w // 4, 3 * w // 4)
        cy = rng.randint(h // 4, 3 * h // 4)

        # Create distance map from center
        y, x = np.ogrid[:h, :w]
        dist = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)

        # Create interference pattern (rainbow rings)
        ring_freq = rng.uniform(0.03, 0.08)
        phase = dist * ring_freq

        # Generate RGB interference (each channel slightly different phase)
        r_shift = np.sin(phase) * 0.5 + 0.5
        g_shift = np.sin(phase + 2 * np.pi / 3) * 0.5 + 0.5
        b_shift = np.sin(phase + 4 * np.pi / 3) * 0.5 + 0.5

        # Mask to affected region (circular)
        max_radius = rng.randint(60, 150)
        ring_mask = np.clip(1 - dist / max_radius, 0, 1) ** 2

        # Apply subtle color shift
        intensity = rng.uniform(0.05, 0.12)
        result[:, :, 0] += (b_shift - 0.5) * ring_mask * intensity * 50
        result[:, :, 1] += (g_shift - 0.5) * ring_mask * intensity * 50
        result[:, :, 2] += (r_shift - 0.5) * ring_mask * intensity * 50

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_moire_pattern(img: Image, rng: RNG, frequency: float = 0.05, angle: float = 15) -> Image:
    """
    Simulate moiré pattern from scanning halftone documents.

    Creates regular interference pattern when document print frequency
    interacts with scanner sampling frequency.
    """
    h, w = img.shape[:2]

    # Create sinusoidal moiré pattern at angle
    angle_rad = np.radians(angle)
    y, x = np.ogrid[:h, :w]

    # Rotated coordinates
    x_rot = x * np.cos(angle_rad) + y * np.sin(angle_rad)
    y_rot = -x * np.sin(angle_rad) + y * np.cos(angle_rad)

    # Two overlapping patterns create moiré
    pattern1 = np.sin(2 * np.pi * frequency * x_rot)
    pattern2 = np.sin(2 * np.pi * frequency * 1.1 * y_rot)  # Slightly different freq

    moire = (pattern1 + pattern2) / 2
    moire = moire * 0.5 + 0.5  # Normalize to [0, 1]

    # Apply as luminance modulation
    intensity = rng.uniform(0.03, 0.08)
    result = img.astype(np.float32)
    result = result * (1 - intensity + intensity * moire[:, :, np.newaxis])

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_chromatic_aberration(img: Image, rng: RNG, shift: int = 2) -> Image:
    """Add lens chromatic aberration (color fringing)."""
    h, w = img.shape[:2]

    # Split channels
    b, g, r = cv2.split(img)

    # Shift red and blue channels slightly
    M_r = np.float32([[1, 0, shift], [0, 1, 0]])
    M_b = np.float32([[1, 0, -shift], [0, 1, 0]])

    r_shifted = cv2.warpAffine(r, M_r, (w, h), borderMode=cv2.BORDER_REFLECT)
    b_shifted = cv2.warpAffine(b, M_b, (w, h), borderMode=cv2.BORDER_REFLECT)

    result = cv2.merge([b_shifted, g, r_shifted])
    return result


def apply_depth_blur(img: Image, rng: RNG, focus_y: float = 0.5) -> Image:
    """Apply depth-based blur (tilt-shift style)."""
    h, w = img.shape[:2]

    # Create blur gradient based on distance from focus line
    focus_line = int(h * focus_y)

    result = img.copy()
    max_blur = 7

    for y in range(0, h, 4):
        dist = abs(y - focus_line) / h
        blur_amount = int(dist * max_blur) * 2 + 1

        if blur_amount > 1:
            strip = result[max(0, y - 2) : min(h, y + 2), :]
            if strip.shape[0] > 0:
                blurred = cv2.GaussianBlur(strip, (blur_amount, blur_amount), 0)
                result[max(0, y - 2) : min(h, y + 2), :] = blurred

    return result


def apply_iso_noise(img: Image, rng: RNG, iso_level: int = 1600) -> Image:
    """Add ISO-dependent chromatic noise."""
    noise_intensity = (iso_level / 100) * 0.01

    result = img.astype(np.float32)

    # Different noise per channel (chromatic)
    for c in range(3):
        channel_noise = np.random.normal(0, noise_intensity * 255, img.shape[:2])
        result[:, :, c] += channel_noise

    return np.clip(result, 0, 255).astype(np.uint8)


# =============================================================================
# 11. EDGE-BASED EFFECTS
# =============================================================================


def apply_dark_edges(img: Image, rng: RNG, intensity: float = 0.3) -> Image:
    """Add aged/accumulated dark borders."""
    h, w = img.shape[:2]

    # Create edge darkening mask
    edge_mask = np.zeros((h, w), dtype=np.float32)
    border_size = int(min(h, w) * 0.1)

    for y in range(h):
        for x in range(w):
            dist = min(x, y, w - 1 - x, h - 1 - y)
            if dist < border_size:
                edge_mask[y, x] = 1 - (dist / border_size)

    # Add noise for irregular edge
    noise = generate_perlin_noise(h, w, rng, scale=0.05)
    edge_mask = edge_mask * (0.7 + noise * 0.3)
    edge_mask = np.clip(edge_mask * intensity, 0, 1)

    result = img.astype(np.float32)
    result = result * (1 - edge_mask[:, :, np.newaxis] * 0.5)

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_feathered_borders(img: Image, rng: RNG, fade_size: int = 50) -> Image:
    """Add soft fading edges."""
    h, w = img.shape[:2]

    # Create alpha mask for edges
    mask = np.ones((h, w), dtype=np.float32)

    for y in range(h):
        for x in range(w):
            dist = min(x, y, w - 1 - x, h - 1 - y)
            if dist < fade_size:
                mask[y, x] = dist / fade_size

    mask = cv2.GaussianBlur(mask, (5, 5), 0)

    # Blend with white background
    result = img.astype(np.float32)
    white = np.ones_like(result) * 255

    result = result * mask[:, :, np.newaxis] + white * (1 - mask[:, :, np.newaxis])

    return np.clip(result, 0, 255).astype(np.uint8)


# =============================================================================
# 12. OCR-SPECIFIC AUGMENTATIONS
# =============================================================================


def apply_character_breakage(img: Image, rng: RNG, erosion_size: int = 1) -> Image:
    """Erode text characters (simulate worn print)."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY_INV)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (erosion_size * 2 + 1, erosion_size * 2 + 1))
    eroded = cv2.erode(binary, kernel, iterations=1)

    # Reconstruct image
    result = img.copy()
    result[binary > eroded] = [255, 255, 255]

    return result


def apply_character_thickening(img: Image, rng: RNG, dilation_size: int = 1) -> Image:
    """Dilate text characters (simulate over-inking)."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY_INV)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (dilation_size * 2 + 1, dilation_size * 2 + 1))
    dilated = cv2.dilate(binary, kernel, iterations=1)

    # Darken dilated regions
    result = img.copy()
    new_ink = dilated > binary

    # Get average ink color from existing text
    ink_color = np.mean(img[binary > 0], axis=0) if np.any(binary > 0) else [0, 0, 0]
    result[new_ink] = ink_color.astype(np.uint8)

    return result


def apply_random_occlusions(img: Image, rng: RNG, num_occlusions: int = 3) -> Image:
    """Add random rectangular occlusions."""
    result = img.copy()
    h, w = img.shape[:2]

    for _ in range(num_occlusions):
        ox = rng.randint(0, w - 20)
        oy = rng.randint(0, h - 10)
        ow = rng.randint(10, 50)
        oh = rng.randint(5, 30)

        # Random gray occlusion
        gray = rng.randint(100, 200)
        cv2.rectangle(result, (ox, oy), (ox + ow, oy + oh), (gray, gray, gray), -1)

    return result


def apply_background_bleed(img: Image, rng: RNG, intensity: float = 0.15) -> Image:
    """Add backside page visibility (bleed-through)."""
    h, w = img.shape[:2]

    # Create fake backside text by mirroring and blurring
    flipped = cv2.flip(img, 1)
    blurred = cv2.GaussianBlur(flipped, (15, 15), 0)

    # Extract dark regions as "text"
    gray = cv2.cvtColor(blurred, cv2.COLOR_BGR2GRAY)
    text_like = (180 - np.clip(gray, 80, 180)) / 100.0

    # Light brown tint
    bleed_color = np.array([180, 190, 200], dtype=np.float32)

    result = img.astype(np.float32)
    for c in range(3):
        result[:, :, c] = result[:, :, c] * (1 - text_like * intensity) + bleed_color[c] * text_like * intensity

    return np.clip(result, 0, 255).astype(np.uint8)


# =============================================================================
# 13. ADVANCED PROCEDURAL EFFECTS
# =============================================================================


def generate_perlin_noise(height: int, width: int, rng: RNG, scale: float = 0.1) -> np.ndarray:
    """Generate Perlin-like noise using multi-octave approach."""
    noise = np.zeros((height, width), dtype=np.float32)

    octaves = 4
    persistence = 0.5

    for octave in range(octaves):
        freq = (2**octave) * scale
        amp = persistence**octave

        # Generate random gradients
        seed = rng.randint(0, 2**31)
        np.random.seed(seed)

        # Simple value noise as approximation
        grid_h = max(2, int(height * freq) + 1)
        grid_w = max(2, int(width * freq) + 1)

        grid = np.random.random((grid_h, grid_w)).astype(np.float32)

        # Interpolate to full size
        interpolated = cv2.resize(grid, (width, height), interpolation=cv2.INTER_CUBIC)

        noise += interpolated * amp

    # Normalize to [-1, 1]
    noise = (noise - noise.min()) / (noise.max() - noise.min() + 1e-6) * 2 - 1

    return noise


def apply_fractal_damage(img: Image, rng: RNG, intensity: float = 0.3) -> Image:
    """Apply fractal/organic decay pattern."""
    h, w = img.shape[:2]

    # Multi-scale noise for fractal appearance
    noise1 = generate_perlin_noise(h, w, rng, scale=0.01)
    noise2 = generate_perlin_noise(h, w, rng, scale=0.03)
    noise3 = generate_perlin_noise(h, w, rng, scale=0.08)

    fractal = noise1 * 0.5 + noise2 * 0.3 + noise3 * 0.2
    fractal = (fractal + 1) / 2  # Normalize to [0, 1]

    # Create damage mask
    threshold = rng.uniform(0.5, 0.7)
    damage_mask = np.where(fractal > threshold, (fractal - threshold) / (1 - threshold), 0)
    damage_mask = damage_mask * intensity

    # Apply as fading/yellowing
    aged_color = np.array([200, 190, 170], dtype=np.float32)

    result = img.astype(np.float32)
    for c in range(3):
        result[:, :, c] = result[:, :, c] * (1 - damage_mask) + aged_color[c] * damage_mask

    return np.clip(result, 0, 255).astype(np.uint8)


def apply_crack_patterns(img: Image, rng: RNG, num_cracks: int = 5) -> Image:
    """Add crack/vein patterns (aged paper)."""
    result = img.copy()
    h, w = img.shape[:2]

    for _ in range(num_cracks):
        # Random starting point
        x = rng.randint(0, w)
        y = rng.randint(0, h)

        # Random walk to create crack
        points = [(x, y)]
        for _ in range(rng.randint(20, 50)):
            dx = rng.randint(-5, 5)
            dy = rng.randint(-5, 5)
            x = np.clip(x + dx, 0, w - 1)
            y = np.clip(y + dy, 0, h - 1)
            points.append((x, y))

        # Draw crack
        points = np.array(points, dtype=np.int32)
        crack_color = (rng.randint(150, 200), rng.randint(140, 190), rng.randint(130, 180))
        cv2.polylines(result, [points], False, crack_color, 1, cv2.LINE_AA)

    return result


# =============================================================================
# COMPOSITE PIPELINE
# =============================================================================


def apply_realistic_pipeline(img: Image, rng: RNG, config: Optional[Dict[str, Any]] = None) -> Image:
    """
    Apply a realistic combination of augmentations.

    Config options:
    - perspective: bool
    - illumination: bool
    - texture: bool
    - aging: bool
    - stains: bool
    - damage: bool
    - noise: bool
    - blur: bool
    """
    config = config or {}
    result = img.copy()

    # Perspective warp
    if config.get("perspective", True) and rng.random() < 0.3:
        result, _ = apply_perspective_warp_cv(result, rng, magnitude=0.08)

    # Uneven illumination
    if config.get("illumination", True) and rng.random() < 0.4:
        result = apply_uneven_illumination(result, rng, intensity=0.2)

    # Paper texture
    if config.get("texture", True) and rng.random() < 0.3:
        result = apply_paper_grain(result, rng, intensity=0.08)

    # Yellow aging
    if config.get("aging", True) and rng.random() < 0.3:
        result = apply_yellowing_cv(result, rng, intensity=0.2)

    # Creases/wrinkles
    if config.get("damage", True) and rng.random() < 0.2:
        result = apply_creases_cv(result, rng, num_creases=rng.randint(1, 2))

    # Coffee stains
    if config.get("stains", True) and rng.random() < 0.15:
        result = apply_coffee_stain_cv(result, rng, num_stains=1)

    # Ink bleeding
    if config.get("damage", True) and rng.random() < 0.1:
        result = apply_ink_bleeding(result, rng, bleed_amount=1)

    # Scanner/capture noise
    if config.get("noise", True) and rng.random() < 0.4:
        result = apply_scanner_noise(result, rng, intensity=0.02)

    # Compression artifacts
    if config.get("compression", True) and rng.random() < 0.3:
        encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), rng.randint(60, 85)]
        _, encoded = cv2.imencode(".jpg", result, encode_param)
        result = cv2.imdecode(encoded, cv2.IMREAD_COLOR)

    # Dark edges / vignette
    if config.get("vignette", True) and rng.random() < 0.25:
        result = apply_dark_edges(result, rng, intensity=0.2)

    # Slight blur
    if config.get("blur", True) and rng.random() < 0.2:
        result = cv2.GaussianBlur(result, (3, 3), 0.5)

    return result
